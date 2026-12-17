"""Auto meklētāja grafiskā saskarne. Tīkla darbi notiek ārpus Tk pavediena."""
import io
import queue
import threading
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import messagebox, ttk

import requests
from PIL import Image, ImageTk, ImageOps

import details
import scrapper
from search import (CSV_FILE, FUEL_LABELS, details_match, filtre_autos,
                    fuel_candidate, load_cars, needs_details, sort_cars)

ALL = "Visi"
PAGE_SIZE = 30
FUEL_OPTIONS = {"Visi": None, "Benzīns vai gāze": "petrol_or_gas", **{
    FUEL_LABELS[key]: key for key in ("petrol", "petrol_gas", "diesel", "hybrid", "electric", "unknown")}}


class AutoMekletajsApp:
    def __init__(self, root):
        self.root = root
        root.title("Auto meklētājs")
        root.geometry("1190x785")
        root.minsize(890, 650)
        self.visi_auto = []
        self.results = []
        self.page = 0
        self.sort_key, self.reverse = "price", False
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.busy = False
        self.image_generation = 0
        self.images = {}
        self.rows = {}
        self.selected_models = []
        self.build_ui()
        self.root.after(75, self.poll_events)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        try:
            self.set_cars(load_cars())
            if not self.visi_auto:
                self.root.after(100, self.update_database)
        except FileNotFoundError:
            self.root.after(100, self.update_database)
        except (OSError, ValueError) as error:
            self.status.set(f"Neizdevās ielādēt CSV: {error}. Atjaunojiet datus.")

    def build_ui(self):
        style = ttk.Style(self.root)
        style.configure("Treeview", rowheight=58)
        style.configure("Heading.TLabel", font=("Segoe UI", 18, "bold"))
        header = ttk.Frame(self.root, padding=(14, 10))
        header.pack(fill="x")
        ttk.Label(header, text="Auto meklētājs", style="Heading.TLabel").pack(side="left")
        self.update_button = ttk.Button(header, text="Atjaunot datubāzi", command=self.update_database)
        self.update_button.pack(side="right")
        self.pages_var = tk.StringVar(value=str(scrapper.MAX_PAGES))
        ttk.Spinbox(header, from_=1, to=20, textvariable=self.pages_var, width=4).pack(side="right", padx=5)
        ttk.Label(header, text="Lapas katram avotam:").pack(side="right")

        f = ttk.LabelFrame(self.root, text="Meklēšanas filtri", padding=12)
        f.pack(fill="x", padx=14, pady=4)
        self.brand = self.combo(f, "Marka", 0, 0, [ALL])
        self.model = self.combo(f, "Modelis", 0, 2, [ALL])
        self.multi_button = ttk.Button(f, text="Vairāki modeļi…", command=self.choose_models)
        self.multi_button.grid(row=0, column=4, sticky="ew", padx=4)
        self.fuel = self.combo(f, "Degviela", 1, 0, list(FUEL_OPTIONS), readonly=True)
        self.transmission = self.combo(f, "Ātrumkārba", 1, 2, [ALL, "Manuāla", "Automāts"], readonly=True)
        self.body = self.combo(f, "Virsbūve", 1, 4, [ALL, "Sedans", "Universāls", "Hečbeks", "Kupeja", "Kabriolets", "Džips", "Minivens", "Pikaps", "Krosovers", "Mikroautobuss"])
        self.entries = {}
        for i, (key, label) in enumerate((("cena_min", "Cena no (€)"), ("cena_max", "Cena līdz (€)"),
              ("gads_min", "Gads no"), ("gads_max", "Gads līdz"),
              ("nobraukums_max", "Nobraukums līdz (km)"), ("volume_min", "Tilpums no (l)"), ("volume_max", "Tilpums līdz (l)"))):
            row, col = 2 + i // 3, 2 * (i % 3)
            ttk.Label(f, text=label).grid(row=row, column=col, sticky="w", padx=4, pady=4)
            entry = ttk.Entry(f, width=16)
            entry.grid(row=row, column=col+1, sticky="ew", padx=4)
            entry.bind("<Return>", lambda e: self.search())
            self.entries[key] = entry
        for col in (1, 3, 5):
            f.columnconfigure(col, weight=1)
        # Cenas augšējā robeža ar slīdni; 0 nozīmē neierobežotu cenu.
        ttk.Label(f, text="Maks. cena").grid(row=4, column=2, sticky="w", padx=4)
        self.price_slider = ttk.Scale(f, from_=0, to=100000, command=self.set_price)
        self.price_slider.grid(row=4, column=3, columnspan=2, sticky="ew", padx=4)
        self.price_slider.set(0)
        controls = ttk.Frame(f)
        controls.grid(row=5, column=0, columnspan=6, sticky="ew", pady=(6, 0))
        self.search_button = ttk.Button(controls, text="Meklēt", command=self.search)
        self.search_button.pack(side="left")
        self.clear_button = ttk.Button(controls, text="Notīrīt filtrus", command=self.reset)
        self.clear_button.pack(side="left", padx=6)
        self.cancel_button = ttk.Button(controls, text="Pārtraukt pārbaudi", command=self.cancel.set, state="disabled")
        self.cancel_button.pack(side="left")
        ttk.Label(controls, text="Precīzai degvielai, kārbai un virsbūvei var būt vajadzīgs internets.").pack(side="right")
        self.brand.bind("<<ComboboxSelected>>", self.brand_changed)
        self.brand.bind("<KeyRelease>", self.brand_changed)
        self.fuel.bind("<<ComboboxSelected>>", self.fuel_changed)
        self.model.bind("<<ComboboxSelected>>", self.single_model)
        self.model.bind("<KeyRelease>", self.single_model)

        bar = ttk.Frame(self.root, padding=(14, 5))
        bar.pack(fill="x")
        self.count = tk.StringVar(value="Atrasti: 0")
        ttk.Label(bar, textvariable=self.count).pack(side="left")
        self.next_button = ttk.Button(bar, text="Nākamā ›", command=lambda: self.move_page(1))
        self.next_button.pack(side="right")
        self.page_label = ttk.Label(bar, text="1 / 1")
        self.page_label.pack(side="right", padx=8)
        self.prev_button = ttk.Button(bar, text="‹ Iepriekšējā", command=lambda: self.move_page(-1))
        self.prev_button.pack(side="right")
        table_frame = ttk.Frame(self.root)
        table_frame.pack(fill="both", expand=True, padx=14)
        columns = ("brand", "model", "year", "fuel", "engine", "mileage", "price")
        self.table = ttk.Treeview(table_frame, columns=columns, show="tree headings", selectmode="browse")
        self.table.heading("#0", text="Foto")
        self.table.column("#0", width=94, stretch=False)
        headers = ("Marka", "Modelis", "Gads", "Degviela", "Motors", "Nobraukums (km)", "Cena (€)")
        widths = (110, 125, 70, 180, 90, 125, 100)
        for key, title, width in zip(columns, headers, widths):
            self.table.heading(key, text=title, command=lambda k=key: self.change_sort(k))
            self.table.column(key, width=width, minwidth=55)
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(side="left", fill="both", expand=True)
        self.table.bind("<Double-1>", lambda e: self.open_details(self.table.identify_row(e.y)))
        self.table.bind("<Return>", lambda e: self.open_details(self.table.focus()))
        bottom = ttk.Frame(self.root, padding=(14, 8))
        bottom.pack(fill="x")
        self.status = tk.StringVar(value="Gatavs")
        ttk.Label(bottom, textvariable=self.status, wraplength=850).pack(side="left", fill="x", expand=True)
        self.detail_button = ttk.Button(bottom, text="Skatīt auto", command=lambda: self.open_details(self.table.focus()))
        self.detail_button.pack(side="right")

    def combo(self, frame, label, row, col, choices, readonly=False):
        ttk.Label(frame, text=label).grid(row=row, column=col, sticky="w", padx=4, pady=4)
        box = ttk.Combobox(frame, values=choices, width=16, state="readonly" if readonly else "normal")
        box.set(ALL)
        box.grid(row=row, column=col+1, sticky="ew", padx=4)
        return box

    @staticmethod
    def selected(widget):
        value = widget.get().strip()
        return "" if value == ALL else value

    def set_price(self, value):
        entry = self.entries["cena_max"]
        entry.delete(0, tk.END)
        price = round(float(value) / 500) * 500
        if price:
            entry.insert(0, str(price))

    def set_cars(self, cars):
        self.visi_auto = cars
        self.fuel_changed()
        self.results = cars[:]
        self.page = 0
        self.render()
        if CSV_FILE.exists():
            stamp = datetime.fromtimestamp(CSV_FILE.stat().st_mtime).strftime("%d.%m.%Y %H:%M")
            self.status.set(f"Datubāze: {len(cars)} auto. Saglabāta: {stamp}.")

    def fuel_changed(self, event=None):
        fuel = FUEL_OPTIONS.get(self.fuel.get())
        brands = sorted({c["brand"] for c in self.visi_auto if fuel_candidate(c, fuel)}, key=str.casefold)
        self.brand["values"] = [ALL] + brands
        if self.selected(self.brand) and self.brand.get() not in brands:
            self.brand.set(ALL)
        self.brand_changed()

    def brand_changed(self, event=None):
        brand = self.selected(self.brand).casefold()
        fuel = FUEL_OPTIONS.get(self.fuel.get())
        models = sorted({c["model"] for c in self.visi_auto if brand and brand in c["brand"].casefold()
                         and fuel_candidate(c, fuel)}, key=str.casefold)
        self.model["values"] = [ALL] + models
        self.model.set(ALL)
        self.selected_models = []
        self.multi_button.configure(text="Vairāki modeļi…", state="normal" if brand else "disabled")
        self.model.configure(state="normal" if brand else "disabled")

    def single_model(self, event=None):
        self.selected_models = []
        self.multi_button.configure(text="Vairāki modeļi…")

    def choose_models(self):
        win = tk.Toplevel(self.root)
        win.title("Modeļu izvēle")
        win.geometry("325x420")
        win.transient(self.root)
        box = tk.Listbox(win, selectmode="multiple", exportselection=False)
        box.pack(expand=True, fill="both", padx=10, pady=10)
        for i, model in enumerate(self.model["values"][1:]):
            box.insert(tk.END, model)
            if model in self.selected_models:
                box.selection_set(i)
        def apply():
            self.selected_models = [box.get(i) for i in box.curselection()]
            self.model.set(ALL)
            self.multi_button.configure(text=f"Modeļi: {len(self.selected_models)}" if self.selected_models else "Vairāki modeļi…")
            win.destroy()
        ttk.Button(win, text="Apstiprināt", command=apply).pack(pady=5)

    def get_filters(self):
        f = {"marka": self.selected(self.brand), "modelis": self.selected(self.model),
             "modeli": self.selected_models[:], "fuel": FUEL_OPTIONS.get(self.fuel.get()),
             "transmission": self.selected(self.transmission), "body_type": self.selected(self.body)}
        if f["transmission"] in ("Automāts", "Automāt"):
            f["transmission"] = "Automāt"
        for key, entry in self.entries.items():
            raw = entry.get().strip().replace(",", ".")
            try:
                value = (float(raw) if key.startswith(("volume", "cena")) else int(raw)) if raw else None
                if value is not None and not 0 <= value < float("inf"):
                    raise ValueError
            except ValueError:
                raise ValueError("Ievadiet derīgu pozitīvu skaitli vai atstājiet lauku tukšu.") from None
            f[key] = value
        for low, high in (("cena_min", "cena_max"), ("gads_min", "gads_max"), ("volume_min", "volume_max")):
            if f[low] is not None and f[high] is not None and f[low] > f[high]:
                raise ValueError("Minimālā vērtība nedrīkst pārsniegt maksimālo.")
        return f

    def search(self):
        if self.busy:
            return
        try:
            filters = self.get_filters()
        except ValueError as error:
            messagebox.showwarning("Filtri", str(error), parent=self.root)
            return
        candidates = filtre_autos(self.visi_auto, filters)
        if not any(needs_details(c, filters) for c in candidates):
            self.show_results(candidates)
            return
        cache = details.load_cache()
        missing = sum(needs_details(c, filters) and details.get_cached_details(c["url"], cache) is None for c in candidates)
        if missing and not messagebox.askyesno("Papildu pārbaude", f"Jāpārbauda līdz {missing} sludinājumiem internetā. Tas var aizņemt vairākas minūtes. Turpināt?", parent=self.root):
            return
        def work():
            found, unavailable = [], 0
            for i, car in enumerate(candidates, 1):
                if self.cancel.is_set():
                    break
                if not needs_details(car, filters):
                    found.append(car)
                    continue
                self.events.put(("status", f"Pārbaude: {i}/{len(candidates)}"))
                try:
                    data = details.get_cached_details(car["url"], cache)
                    if data is None:
                        if self.cancel.wait(scrapper.DELAY):
                            break
                        data = details.get_details(car["url"])
                    if details_match(car, data, filters):
                        refined = dict(car)
                        if data.get("fuel") not in (None, "unknown"):
                            refined["fuel"] = data["fuel"]
                        found.append(refined)
                except (requests.RequestException, OSError, ValueError):
                    unavailable += 1
            return found, unavailable, self.cancel.is_set()
        self.start_work(work, self.finish_search, cancellable=True)

    def finish_search(self, result):
        found, unavailable, cancelled = result
        self.show_results(found)
        msg = "Pārbaude pārtraukta; parādīti daļēji rezultāti." if cancelled else "Pārbaude pabeigta."
        if unavailable:
            msg += f" Neizdevās pārbaudīt: {unavailable}."
        self.status.set(msg)

    def show_results(self, rows):
        self.results, self.page = rows, 0
        self.render()
        self.status.set("Meklēšana pabeigta.")

    def reset(self):
        if self.busy:
            return
        self.fuel.set(ALL)
        self.brand.set(ALL)
        self.transmission.set(ALL)
        self.body.set(ALL)
        self.fuel_changed()
        self.price_slider.set(0)
        for entry in self.entries.values():
            entry.delete(0, tk.END)
        self.show_results(self.visi_auto[:])

    def change_sort(self, key):
        self.reverse = not self.reverse if key == self.sort_key else False
        self.sort_key, self.page = key, 0
        self.render()

    def move_page(self, delta):
        self.page += delta
        self.render()

    def render(self):
        self.image_generation += 1
        generation = self.image_generation
        self.table.delete(*self.table.get_children())
        self.images, self.rows = {}, {}
        ordered = sort_cars(self.results, self.sort_key, self.reverse)
        pages = max(1, (len(ordered) + PAGE_SIZE - 1) // PAGE_SIZE)
        self.page = min(max(0, self.page), pages - 1)
        slice_ = ordered[self.page*PAGE_SIZE:(self.page+1)*PAGE_SIZE]
        thumbnails = []
        for car in slice_:
            mileage = car.get("mileage")
            iid = self.table.insert("", "end", values=(car["brand"], car["model"], car["year"] or "–",
                    FUEL_LABELS.get(car.get("fuel"), "Nav norādīts"), car["engine"],
                    f"{mileage:,}".replace(",", " ") if mileage is not None else "–", f"{car['price']:,}".replace(",", " ")))
            self.rows[iid] = car
            if car.get("image_url"):
                thumbnails.append((iid, car["image_url"]))
        self.count.set(f"Atrasti sludinājumi: {len(ordered)}")
        self.page_label.configure(text=f"{self.page+1} / {pages}")
        self.prev_button.configure(state="normal" if self.page else "disabled")
        self.next_button.configure(state="normal" if self.page+1 < pages else "disabled")
        if thumbnails:
            def fetch_images():
                for iid, url in thumbnails:
                    if generation != self.image_generation:
                        break
                    try:
                        response = requests.get(url, timeout=5)
                        response.raise_for_status()
                        if len(response.content) > 2_000_000:
                            continue
                        with Image.open(io.BytesIO(response.content)) as original:
                            original.thumbnail((86, 52))
                            image = original.copy()
                        self.events.put(("image", generation, iid, image))
                    except (requests.RequestException, OSError, ValueError):
                        continue
            threading.Thread(target=fetch_images, daemon=True).start()

    def update_database(self):
        if self.busy:
            return
        try:
            pages = int(self.pages_var.get())
            if not 1 <= pages <= 20:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Lapu skaits", "Ievadiet skaitli no 1 līdz 20.", parent=self.root)
            return
        self.status.set("Notiek datubāzes atjaunošana. Tas var aizņemt vairākas minūtes…")
        def work():
            scrapper.update_database(max_pages=pages, progress=lambda message: self.events.put(("status", message)), cancel=self.cancel)
            return load_cars()
        def failed(error):
            self.status.set(str(error))
            if not isinstance(error, scrapper.UpdateCancelled):
                messagebox.showerror("Atjaunošana neizdevās", str(error), parent=self.root)
        self.start_work(work, self.set_cars, on_error=failed, cancellable=True)

    def open_details(self, iid):
        if self.busy or iid not in self.rows:
            return
        car = self.rows[iid]
        win = tk.Toplevel(self.root)
        win.title(f"{car['brand']} {car['model']}")
        win.geometry("940x645")
        win.minsize(780, 520)
        win.transient(self.root)

        header = ttk.Frame(win, padding=(16, 12, 16, 4))
        header.pack(fill="x")
        ttk.Label(header, text=f"{car['brand']} {car['model']}  •  {car['price']} €",
                  style="Heading.TLabel").pack(side="left")
        ttk.Button(header, text="Atvērt SS.COM", command=lambda: webbrowser.open(car["url"])).pack(side="right")
        status = ttk.Label(win, text="Ielādē detalizētu informāciju…", wraplength=850)
        status.pack(anchor="w", padx=16, pady=(0, 7))

        # Galvenie parametri un auto foto vienmēr ir redzami bez ritināšanas.
        overview = ttk.Frame(win, padding=(16, 0, 16, 8))
        overview.pack(fill="x")
        photo = tk.Canvas(overview, width=320, height=222, bg="#e7e9ec", highlightthickness=0)
        photo.pack(side="left", anchor="n", padx=(0, 16))
        photo.create_text(160, 111, text="Ielādē foto…", fill="#626b75")
        specs = ttk.LabelFrame(overview, text="Pamatinformācija", padding=8)
        specs.pack(side="left", fill="both", expand=True)
        fields = (("production_date", "Izlaiduma datums"), ("engine", "Motors"),
                  ("fuel", "Degviela"), ("transmission", "Ātrumkārba"),
                  ("mileage_exact", "Nobraukums (km)"), ("body_type", "Virsbūve"),
                  ("inspection", "Tehniskā apskate"), ("color", "Krāsa"))
        values = {}
        for row, (key, title) in enumerate(fields):
            ttk.Label(specs, text=title + ":").grid(row=row, column=0, sticky="nw", padx=(0, 12), pady=2)
            if key == "color":
                color_row = ttk.Frame(specs)
                color_row.grid(row=row, column=1, sticky="w", pady=2)
                swatch = tk.Canvas(color_row, width=25, height=17, highlightthickness=0)
                swatch.pack(side="left", padx=(0, 6))
                values[key] = ttk.Label(color_row, text="–", wraplength=290)
                values[key].pack(side="left")
            else:
                values[key] = ttk.Label(specs, text="–", wraplength=330)
                values[key].grid(row=row, column=1, sticky="w", pady=2)
        specs.columnconfigure(1, weight=1)

        # Aprīkojuma vienības grupē pēc kategorijām, nevis katru savā rindā.
        frame = ttk.LabelFrame(win, text="Aprīkojums", padding=8)
        frame.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        text = tk.Text(frame, wrap="word", font=("Segoe UI", 10), relief="flat", padx=6, pady=4, height=8)
        text.tag_configure("category", font=("Segoe UI", 10, "bold"), spacing1=5)
        scroll = ttk.Scrollbar(frame, command=text.yview)
        text.configure(yscrollcommand=scroll.set, state="disabled")
        scroll.pack(side="right", fill="y")
        text.pack(fill="both", expand=True)
        footer = ttk.Frame(win, padding=(16, 3, 16, 10))
        footer.pack(fill="x")

        def show_photo(image):
            photo.delete("all")
            if image is None:
                photo.create_text(160, 111, text="Foto nav pieejams", fill="#626b75")
            else:
                # Saglabā atsauci uz PhotoImage, kamēr atvērta kartīte.
                photo.image = ImageTk.PhotoImage(image)
                photo.create_image(160, 111, image=photo.image)

        def paint(data):
            display_data = dict(data)
            display_data["production_date"] = data.get("production_date") or car.get("year")
            display_data["engine"] = data.get("engine") or car.get("engine")
            fuel = data.get("fuel")
            if fuel in (None, "unknown"):
                fuel = car.get("fuel")
            display_data["fuel"] = FUEL_LABELS.get(fuel, "Nav norādīts")
            mileage = data.get("mileage_exact")
            if mileage is None:
                mileage = car.get("mileage")
                display_data["mileage_exact"] = ("~ " + f"{mileage:,}".replace(",", " ")) if mileage is not None else None
            else:
                display_data["mileage_exact"] = f"{mileage:,}".replace(",", " ")
            swatch.delete("all")
            color = data.get("color_hex")
            color_name = data.get("color") or "Nav norādīts"
            if color:
                try:
                    swatch.create_rectangle(1, 1, 24, 16, fill=color, outline="#808080")
                    color_name += f" ({color.upper()})"
                except tk.TclError:
                    pass
            display_data["color"] = color_name
            for key, label in values.items():
                value = display_data.get(key)
                label.configure(text=str(value) if value is not None else "Nav norādīts")
            text.configure(state="normal")
            text.delete("1.0", tk.END)
            for category, items in (data.get("equipment") or {}).items():
                if items:
                    text.insert(tk.END, f"{category}: ", "category")
                    text.insert(tk.END, ", ".join(items) + "\n")
            if text.index("end-1c") == "1.0":
                text.insert(tk.END, "Sludinājumā nav strukturētu aprīkojuma datu.")
            text.configure(state="disabled")
            text.yview_moveto(0)

        def download_photo(data):
            urls = dict.fromkeys(filter(None, (data.get("photo_url"), car.get("image_url"))))
            for url in urls:
                try:
                    response = requests.get(url, timeout=8)
                    response.raise_for_status()
                    if len(response.content) > 10_000_000:
                        continue
                    with Image.open(io.BytesIO(response.content)) as original:
                        image = ImageOps.exif_transpose(original).convert("RGB")
                        return ImageOps.contain(image, (320, 222), Image.Resampling.LANCZOS)
                except (requests.RequestException, OSError, ValueError):
                    continue
            return None

        def work(force):
            error = None
            try:
                data = details.get_details(car["url"], refresh=force)
            except (requests.RequestException, OSError, ValueError) as exc:
                data, error = {}, str(exc)
            return data, download_photo(data), error

        def display(result):
            if not win.winfo_exists():
                return
            data, image, error = result
            paint(data)
            show_photo(image)
            status.configure(text=f"Detalizācija nav pieejama: {error}." if error else "Informācija par automašīnu")
            refresh_button.configure(state="normal")

        def handle_error(error):
            if win.winfo_exists():
                status.configure(text=f"Detalizācija nav pieejama: {error}.")
                refresh_button.configure(state="normal")

        def refresh(force=False):
            if self.busy:
                return
            status.configure(text="Ielādē detalizētu informāciju…")
            refresh_button.configure(state="disabled")
            self.start_work(lambda: work(force), display, on_error=handle_error)

        refresh_button = ttk.Button(footer, text="Atjaunot kartīti", command=lambda: refresh(True))
        refresh_button.pack(side="left")
        ttk.Button(footer, text="Aizvērt", command=win.destroy).pack(side="right")
        paint({})
        if iid in self.images:
            photo.delete("all")
            photo.image = self.images[iid]
            photo.create_image(160, 111, image=photo.image)
        refresh()

    def start_work(self, work, done, on_error=None, cancellable=False):
        self.busy = True
        self.cancel.clear()
        for widget in (self.search_button, self.update_button, self.clear_button, self.detail_button):
            widget.configure(state="disabled")
        self.cancel_button.configure(state="normal" if cancellable else "disabled")
        def run():
            try:
                self.events.put(("done", done, work()))
            except Exception as error:
                self.events.put(("error", on_error, error))
        threading.Thread(target=run, daemon=True).start()

    def poll_events(self):
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            if event[0] == "image":
                _, generation, iid, image = event
                if generation == self.image_generation and self.table.exists(iid):
                    self.images[iid] = ImageTk.PhotoImage(image)
                    self.table.item(iid, image=self.images[iid])
            elif event[0] == "status":
                self.status.set(event[1])
            else:
                self.busy = False
                for widget in (self.search_button, self.update_button, self.clear_button, self.detail_button):
                    widget.configure(state="normal")
                self.cancel_button.configure(state="disabled")
                _, callback, payload = event
                if event[0] == "done":
                    callback(payload)
                elif callback:
                    callback(payload)
                else:
                    self.status.set(f"Darbība neizdevās: {payload}")
                    messagebox.showerror("Kļūda", str(payload), parent=self.root)
        self.root.after(75, self.poll_events)

    def close(self):
        if self.busy and not messagebox.askyesno("Aizvērt", "Darbība vēl notiek. Aizvērt programmu?", parent=self.root):
            return
        self.cancel.set()
        self.image_generation += 1
        self.root.destroy()


if __name__ == "__main__":
    from main import main
    main()
