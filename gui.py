import csv
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk
from search import filtre_autos
from scrapper import get_brand_names

CSV_FILE = Path(__file__).parent / "cars.csv"


def ieladet_auto():
    """Nolasa cars.csv un pārvērš skaitliskās vērtības uz int."""
    if not CSV_FILE.exists():
        messagebox.showerror("Kļūda", "Fails cars.csv nav atrasts! Vispirms palaid scrapper.py.")
        return []

    auto_saraksts = []
    with open(CSV_FILE, mode="r", encoding="utf-8") as f:
        """csv.DictReader(f) automātiski paņem CSV faila pašu pirmo rindu (virsrakstus: brand, model, year, price u.c.) un katru nākamo rindu pārvērš par vārdnīcu"""
        reader = csv.DictReader(f)
        for rinda in reader:
            if rinda["price"]:
                rinda["price"] = int(rinda["price"])
            else:
                continue  # Ja cena nav norādīta, izlaist šo ierakstu
            if rinda["year"]:
                rinda["year"] = int(rinda["year"]) 
            else:
                rinda["year"] = None
            if rinda["mileage"]:
                rinda["mileage"] = int(rinda["mileage"])
            else:
                rinda["mileage"] = None
                
            
            
    
            auto_saraksts.append(rinda)
    return auto_saraksts


def parverst_skaitli(teksts):
    """Palīgfunkcija: pārvērš ievadīto tekstu par skaitli vai atgriež None."""
    teksts = teksts.strip()
    if not teksts:
        return None
    try:
        return int(teksts)
    except ValueError:
        return None


class AutoMekletajsApp:#apvieno visu programmas logu, pogas un funkcijas vienā kopīgā blokā, lai dalīties ar datiem (self.visi_auto).
    def __init__(self, root):#root ir Windows logs
        self.root = root#dod logam vārdu self.root
        self.root.title("Auto Meklētājs")
        self.root.geometry("950x600")

        self.visi_auto = ieladet_auto()#ņem visus csv datus un pārtaisa par int
        self.izveidot_saskarni()
        self.atjaunot_tabulu(self.visi_auto)

    def izveidot_saskarni(self):
        # Filtru rāmis augšpusē
        filtru_ramis = ttk.LabelFrame(self.root, text="Meklēšanas filtri", padding=10)
        filtru_ramis.pack(fill="x", padx=10, pady=5)
#markas saraksts
        markas = set(get_brand_names({}).values())
        for auto in self.visi_auto:
            if auto.get("brand"):
                markas.add(auto["brand"])

        marku_saraksts = ["Visas"] + sorted(markas)
        

#pogas un logi
        ttk.Label(filtru_ramis, text="Marka:").grid(row=0, column=0, sticky="w", padx=5)

        self.marka_entry = ttk.Combobox(
            filtru_ramis,
            values=marku_saraksts,
            width=15,
            
        )
        self.marka_entry.set("Visas")  # Sākumā parāda "Visas", nevis tukšu lodziņu
        self.marka_entry.grid(row=0, column=1, padx=5, pady=2)

        #dzinejs
        dzineji = {auto["engine"] for auto in self.visi_auto if auto.get("engine")}
        dzineju_saraksts = ["Visi"] + sorted(dzineji)
        ttk.Label(filtru_ramis, text="dzinējs:").grid(row=7, column=0, sticky="w", padx=5)
        self.dzinejs_entry = ttk.Combobox(filtru_ramis, values=dzineju_saraksts, width=15)
        self.dzinejs_entry.set("Visi")
        self.dzinejs_entry.grid(row=7, column=1, padx=5, pady=2)
        

#modļu dati pēc markas
        self.dzinejs_entry.bind("<<ComboboxSelected>>", self.atjaunot_modelus)#nostrādā kad izvēlas dzineju
        self.dzinejs_entry.bind("<KeyRelease>", self.atjaunot_modelus)#nostrādā pēc dzineja ierakstīšanas
        self.marka_entry.bind("<<ComboboxSelected>>", self.atjaunot_modelus)#nostrādā kad izvēlas marku
        self.marka_entry.bind("<KeyRelease>", self.atjaunot_modelus)#nostrādā pēc markas ierakstīšanas

        ttk.Label(filtru_ramis, text="Modelis:").grid(row=0, column=2, sticky="w", padx=5)
        self.modelis_entry = ttk.Combobox(filtru_ramis, width=15)
        self.modelis_entry.set("Visi")
        self.modelis_entry.grid(row=0, column=3, padx=5, pady=2)
        self.atjaunot_modelus()#lai uzreiz būtu


        ttk.Label(filtru_ramis, text="Cena no (€):").grid(row=1, column=0, sticky="w", padx=5)
        self.cena_min_entry = ttk.Entry(filtru_ramis, width=15)
        self.cena_min_entry.grid(row=1, column=1, padx=5, pady=2)

        ttk.Label(filtru_ramis, text="Cena līdz (€):").grid(row=1, column=2, sticky="w", padx=5)
        self.cena_max_entry = ttk.Entry(filtru_ramis, width=15)
        self.cena_max_entry.grid(row=1, column=3, padx=5, pady=2)

        ttk.Label(filtru_ramis, text="Gads no:").grid(row=2, column=0, sticky="w", padx=5)
        self.gads_min_entry = ttk.Entry(filtru_ramis, width=15)
        self.gads_min_entry.grid(row=2, column=1, padx=5, pady=2)

        ttk.Label(filtru_ramis, text="Gads līdz:").grid(row=2, column=2, sticky="w", padx=5)
        self.gads_max_entry = ttk.Entry(filtru_ramis, width=15)
        self.gads_max_entry.grid(row=2, column=3, padx=5, pady=2)

        ttk.Label(filtru_ramis, text="Maks. nobraukums:").grid(row=0, column=4, sticky="w", padx=5)
        self.nobraukums_entry = ttk.Entry(filtru_ramis, width=15)
        self.nobraukums_entry.grid(row=0, column=5, padx=5, pady=2)

        # Pogas
        meklet_poga = ttk.Button(filtru_ramis, text="Meklēt", command=self.meklet)
        meklet_poga.grid(row=1, column=4, columnspan=2, sticky="ew", padx=5, pady=2)

        notirit_poga = ttk.Button(filtru_ramis, text="Notīrīt filtrus", command=self.notirit)
        notirit_poga.grid(row=2, column=4, columnspan=2, sticky="ew", padx=5, pady=2)

        # Rezultātu skaita uzraksts
        self.skaits_label = ttk.Label(self.root, text="")
        self.skaits_label.pack(anchor="w", padx=12)

        # Rezultātu tabula
        kolonnas = ("brand", "model", "year", "engine", "mileage", "price", "url")
        self.tabula = ttk.Treeview(self.root, columns=kolonnas, show="headings")

        virsraksti = {
            "brand": "Marka",
            "model": "Modelis",
            "year": "Gads",
            "engine": "Dzinējs",
            "mileage": "Nobraukums (km)",
            "price": "Cena (€)",
            "url": "Saite",
        }

        for kol in kolonnas:
            self.tabula.heading(kol, text=virsraksti[kol])
            self.tabula.column(kol, width=110 if kol != "url" else 220)#url kollonnas platums x2

        self.tabula.pack(fill="both", expand=True, padx=10, pady=5)#ieliek tabulu logā zem filtriem:
        self.tabula.bind("<Double-1>", self.atvert_saiti)# piesaista tabulai dubultklikšķa saites atveri

    def meklet(self):
            
        marka = self.marka_entry.get().strip().lower()
        if marka == "visas":
            marka = ""
        
        dzinejs = self.dzinejs_entry.get().strip().lower()
        if dzinejs == "visi":
            dzinejs = ""

        models = self.modelis_entry.get().strip().lower()
        if models == "visi":
            models = ""
       
        filtri = {
        "marka": marka,
        "modelis": models,
        "dzinejs": dzinejs,
        "cena_min": parverst_skaitli(self.cena_min_entry.get()),
        "cena_max": parverst_skaitli(self.cena_max_entry.get()),
        "gads_min": parverst_skaitli(self.gads_min_entry.get()),
        "gads_max": parverst_skaitli(self.gads_max_entry.get()),
        "nobraukums_max": parverst_skaitli(self.nobraukums_entry.get()),
        }
        atrastie = filtre_autos(self.visi_auto, filtri)
        self.atjaunot_tabulu(atrastie)

    def atjaunot_modelus(self, event=None):
        izveleta_marka = self.marka_entry.get().strip().lower()
        izveleta_dzinejs = self.dzinejs_entry.get().strip().lower()
        modeli = set()
        for auto in self.visi_auto:
            auto_marka = auto.get("brand", "").lower()
            auto_engine = auto.get("engine", "").lower()
            auto_modelis = auto.get("model")

            
 
            # Ja izvēlēts "Visas" vai marka sakrīt ar izvēlēto -> pievienojam modeli sarakstam
            if auto_modelis and (izveleta_marka in ("", "visas") or izveleta_marka in auto_marka):
                modeli.add(auto_modelis)

        self.modelis_entry["values"] = ["Visi"] + sorted(modeli)
        self.modelis_entry.set("Visi")   


    def notirit(self):
        for lauks in (
            self.marka_entry,
            self.dzinejs_entry,
            self.modelis_entry,
            self.cena_min_entry,
            self.cena_max_entry,
            self.gads_min_entry,
            self.gads_max_entry,
            self.nobraukums_entry,
        ):
            lauks.delete(0, tk.END)# izdzēš saturu no konkrētā lodziņa no 0 līdz pē'dejam tk.end
        self.atjaunot_tabulu(self.visi_auto)

    def atjaunot_tabulu(self, saraksts):
        for rinda in self.tabula.get_children():# paņem sarakstu ar visām pašreizējām rindām, kas redzamas tabulā.
            self.tabula.delete(rinda)

        for auto in saraksts:
            self.tabula.insert("", "end",
               
                values=(
                    auto.get("brand", ""),
                    auto.get("model", ""),
                    auto.get("year") or "-",
                    auto.get("engine", ""),
                    auto.get("mileage") or "-",
                    auto.get("price") or "-",
                    auto.get("url", ""),
                ),
            )
        self.skaits_label.config(text=f"Atrasti sludinājumi: {len(saraksts)} (dubultklikšķis uz rindas atver sludinājumu)")

    def atvert_saiti(self, event):
        izveletais = self.tabula.focus()
        if izveletais:
            vertibas = self.tabula.item(izveletais, "values")
            if vertibas and len(vertibas) >= 7:
                webbrowser.open(vertibas[6])


if __name__ == "__main__":
    root = tk.Tk()#izveido pašu galveno, tukšo programmas logu
    app = AutoMekletajsApp(root)#app
    root.mainloop()#bezgala cikls 
