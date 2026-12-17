import requests
import csv
import time
import re
from math import isfinite
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlsplit, urlunsplit


BASE_URL = "https://www.ss.com/lv/transport/cars/"
CSV_FILE = Path(__file__).parent / "cars.csv"

DELAY = 2
MAX_PAGES = 2

COLUMNS = [
    "brand",
    "model",
    "year",
    "engine",
    "mileage",
    "price",
    "url",
    "fuel",
    "engine_volume",
    "image_url"
]


# Automašīnu marku iegūšana
def get_brands():

    response = requests.get(BASE_URL, timeout=15)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    brands = {}

    excluded = [
        "new",
        "search",
        "rss",
        "others",
        "exclusive-cars",
        "electric-cars",
        "retro-cars",
        "sport-cars",
        "tuned-cars",
        "exchange"
    ]

    for link in soup.find_all("a", href=True):

        href = link["href"]
        name = link.get_text(" ", strip=True)

        if href.startswith("/lv/transport/cars/"):

            path = href.removeprefix("/lv/transport/cars/")
            path = path.strip("/")

            if not path or "/" in path or not name:
                continue

            if path in excluded:
                continue

            if path.endswith(".html"):
                continue

            brands[name] = urljoin(BASE_URL, href)

    return brands


# Nosaukuma normalizēšana
def normalize_car_name(full_name):

    full_name = " ".join(full_name.split())

    prefixes = [
        "Other brand ",
        "Cits zīmols ",
        "Cita marka ",
        "Citas markas "
    ]

    for prefix in prefixes:

        if full_name.lower().startswith(prefix.lower()):

            full_name = full_name[len(prefix):].strip()
            break

    return full_name


# Automašīnu marku nosaukumu vārdnīca
def get_brand_names(brands):

    additional_brands = {
        "bmw": "BMW",
        "byd": "BYD",
        "mg": "MG",
        "gmc": "GMC",
        "jac": "JAC",
        "baw": "BAW",
        "nio": "NIO",
        "xpeng": "XPeng",
        "skywell": "Skywell",
        "zeekr": "Zeekr",
        "polestar": "Polestar",
        "smart": "Smart",
        "kia": "Kia",
        "mini": "Mini",
        "mercedes": "Mercedes",
        "mercedes benz": "Mercedes",
        "mercedes-benz": "Mercedes",
        "land rover": "Land Rover",
        "alfa romeo": "Alfa Romeo",
        "aston martin": "Aston Martin",
        "rolls royce": "Rolls-Royce",
        "rolls-royce": "Rolls-Royce",
        "great wall": "Great Wall",
        "moskvich": "Moskvich",
        "moskvitch": "Moskvich",
        "moskvič": "Moskvich",
        "buick": "Buick",
        "cadillac": "Cadillac",
        "lincoln": "Lincoln",
        "dongfeng": "Dongfeng",
        "hummer": "Hummer",
        "pontiac": "Pontiac",
        "acura": "Acura",
        "genesis": "Genesis",
        "uaz": "UAZ",
        "zaz": "ZAZ",
        "izh": "IZH",
        "lada": "Lada",
        "vaz": "Vaz",
        "gaz": "Gaz",
        "chery": "Chery",
        "geely": "Geely",
        "hongqi": "Hongqi",
        "maserati": "Maserati",
        "bentley": "Bentley",
        "ferrari": "Ferrari",
        "lamborghini": "Lamborghini",
        "lotus": "Lotus",
        "rivian": "Rivian",
        "lucid": "Lucid"
    }

    brand_names = {
        brand.lower(): brand
        for brand in brands
    }

    brand_names.update(additional_brands)

    return brand_names


# Automašīnas markas un modeļa atdalīšana
def split_car_name(full_name, brand_names):

    full_name = normalize_car_name(full_name)

    if full_name.lower() in (
        "",
        "-",
        "other brand",
        "cita marka",
        "citas markas",
        "other",
        "citi"
    ):
        return "Citas markas", "Citi"

    # Garāko marku nosaukumu pārbaude vispirms
    sorted_brands = sorted(
        brand_names,
        key=len,
        reverse=True
    )

    for brand in sorted_brands:

        if full_name.lower().startswith(brand + " "):

            model = full_name[len(brand):].strip()

            return brand_names[brand], model

    parts = full_name.split(maxsplit=1)

    if len(parts) == 2:

        brand = parts[0]
        model = parts[1]

        brand = brand_names.get(
            brand.lower(),
            brand.capitalize()
        )

        return brand, model

    brand = brand_names.get(
        full_name.lower(),
        full_name.capitalize()
    )

    return brand, "Citi"


# Modeļa nosaukuma normalizēšana
def normalize_model(model):

    model = " ".join(model.split())

    unknown_models = {
        "",
        "-",
        "another",
        "anader",
        "other",
        "others",
        "cits",
        "citi",
        "cita",
        "citas",
        "cits modelis",
        "other model"
    }

    if model.lower() in unknown_models:

        return "Citi"

    return model


# Aprīkojuma sludinājumu pārbaude
def is_equipment(brand, model):
    brand = " ".join((brand or "").casefold().split())
    model = " ".join((model or "").casefold().split())

    # Zināmi uzlādes iekārtu, nevis automašīnu ražotāji.
    excluded_brands = {
        "webasto", "wallbox", "autel", "easee", "go-e", "zaptec",
        "metallolom", "metāllūžņi", "reach", "e-mignze", "emignze",
        "dlieca", "chargepoint", "zencar", "duosida", "evlink",
        "schneider electric", "teltonika", "victron", "abb",
    }
    if brand in excluded_brands:
        return True

    # Pārbauda tikai marku/modeli, nevis auto aprakstu, kurā var būt minēta
    # komplektā iekļauta uzlādes ierīce. Neizslēdz auto ar mazu cenu.
    name = f"{brand} {model}"
    if re.search(r"\b(?:pevc\s*\d+|wallbox|evse|charging station|charging cable|"
                 r"uzlādes stacija|uzlādes iekārta|uzlādes kabelis|lādētājs|"
                 r"зарядная станция|зарядное устройство)\b", name):
        return True
    # Jaudas apzīmējums bez automašīnas modeļa ir raksturīgs lādētājiem.
    if brand in {"citas markas", "other", "citi"} and re.search(r"\b\d+\s*kw\b", model):
        return True
    return False


# Dzinēja parametru noteikšana
def parse_engine(engine):

    engine = "".join(engine.split()).upper()

    if engine == "E":

        return "electric", None

    if engine in ("-", ""):

        return "unknown", None

    if engine.endswith("D"):

        fuel = "diesel"
        volume = engine[:-1]

    elif engine.endswith("H"):

        fuel = "hybrid"
        volume = engine[:-1]

    else:

        fuel = "petrol_or_gas"
        volume = engine

    try:

        volume = float(volume)
        if not isfinite(volume) or volume <= 0:
            raise ValueError

    except ValueError:

        volume = None
        fuel = "unknown"

    return fuel, volume


# Nobraukuma apstrāde
def parse_mileage(mileage):

    mileage = "".join(mileage.split())

    if mileage in ("-", ""):

        return None

    try:

        if "tūkst." in mileage:

            return int(
                mileage.replace("tūkst.", "")
            ) * 1000

        return int(mileage.replace(",", ""))

    except ValueError:

        return None


# Cenas formāts: tūkstošu atdalītāji un, ja norādīti, centi.
def parse_price(value):
    value = "".join(value.split()).removesuffix("€")
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d{1,2})?", value):
        value = value.replace(",", "")
    elif re.fullmatch(r"\d+(,\d{1,2})?", value):
        value = value.replace(",", ".")
    elif not re.fullmatch(r"\d+(\.\d{1,2})?", value):
        raise ValueError("Nederīga cena")
    number = float(value)
    if not isfinite(number) or number <= 0:
        raise ValueError("Nederīga cena")
    return int(number) if number.is_integer() else number


# Automašīnu datu iegūšana no vienas lapas
def get_cars(source, url, brand_names=None):

    if brand_names is None:

        brand_names = get_brand_names({})

    response = requests.get(url, timeout=15)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    cars = []

    for row in soup.find_all("tr"):

        cells = row.find_all("td", recursive=False)

        values = []

        for cell in cells:

            values.append(
                cell.get_text(" ", strip=True)
            )

        car_brand = source

        # Elektromobiļu sadaļa
        if source == "Elektromobīļi" and len(cells) == 7:

            full_name = values[3]

            car_brand, model = split_car_name(
                full_name,
                brand_names
            )

            year = values[4]
            engine = "E"
            mileage = values[5]
            price = values[6]

        # Citu automašīnu marku sadaļa
        elif source == "Citas markas" and len(cells) == 8:

            full_name = values[3]

            car_brand, model = split_car_name(
                full_name,
                brand_names
            )

            year = values[4]
            engine = values[5]
            mileage = values[6]
            price = values[7]

        # Tesla sadaļa
        elif source == "Tesla" and len(cells) == 7:

            model = values[3]
            year = values[4]
            engine = "E"
            mileage = values[5]
            price = values[6]

        # Standarta tabulas struktūra
        elif len(cells) == 8 and source != "Elektromobīļi":

            model = values[3]
            year = values[4]
            engine = values[5]
            mileage = values[6]
            price = values[7]

        else:

            continue

        # Markas nosaukuma normalizēšana
        car_brand = brand_names.get(
            car_brand.lower(),
            car_brand
        )

        # Modeļa nosaukuma normalizēšana
        model = normalize_model(model)

        # Aprīkojuma sludinājumu izslēgšana
        if is_equipment(car_brand, model):

            print(
                f"Izlaists aprīkojums: "
                f"{car_brand} {model}"
            )

            continue

        # Pārdošanas sludinājumu filtrēšana
        if not price.endswith("€"):

            continue

        # Gada un cenas apstrāde
        try:

            year = int(year)

            price = parse_price(price)

        except ValueError:

            continue

        # Nobraukuma apstrāde
        mileage = parse_mileage(mileage)

        # Dzinēja parametri
        engine = "".join(engine.split()).upper()

        fuel, engine_volume = parse_engine(engine)

        # Sludinājuma saite
        link = cells[2].find("a", href=True)

        if link is None:

            continue

        car_url = urljoin(url, link["href"])

        parts = urlsplit(car_url)
        car_url = urlunsplit(("https", "www.ss.com", parts.path, "", ""))
        if parts.hostname not in ("www.ss.com", "ss.com", "www.ss.lv", "ss.lv"):
            continue
        if "/msg/lv/transport/cars/" not in car_url:

            continue

        # Saraksta priekšskatījuma attēls (ja sludinājumā tas ir pieejams).
        image = cells[1].find("img")
        image_url = ""
        if image:
            src = image.get("data-src") or image.get("src")
            if src:
                candidate = urljoin(url, src)
                if urlsplit(candidate).scheme in ("http", "https"):
                    image_url = candidate

        # Automašīnas datu vārdnīca
        car = {
            "brand": car_brand,
            "model": model,
            "year": year,
            "engine": engine,
            "mileage": mileage,
            "price": price,
            "url": car_url,
            "fuel": fuel,
            "engine_volume": engine_volume,
            "image_url": image_url
        }

        cars.append(car)

    # Nākamās lapas atrašana
    next_page = None

    for link in soup.find_all("a", href=True):

        if link.get_text(" ", strip=True) == "Nākamie":

            next_page = urljoin(url, link["href"])
            break

    return cars, next_page


# Precīzāku dublikāta datu apvienošana
def _merge_car(existing, candidate):
    for field, unknown in (("brand", "Citas markas"), ("model", "Citi")):
        if existing[field] == unknown:
            existing[field] = candidate[field]

    if not existing.get("image_url") and candidate.get("image_url"):
        existing["image_url"] = candidate["image_url"]

    fuel = existing["fuel"]
    candidate_fuel = candidate["fuel"]

    # Pretrunas gadījumā saglabā pirmos noteiktos dzinēja datus
    if (
        (fuel == "unknown" and candidate_fuel != "unknown")
        or (fuel == "petrol_or_gas" and candidate_fuel in ("petrol", "petrol_gas", "electric", "hybrid", "diesel"))
        or (
            fuel == candidate_fuel != "unknown"
            and existing["engine_volume"] is None
            and candidate["engine_volume"] is not None
        )
    ):
        for field in ("fuel", "engine", "engine_volume"):
            existing[field] = candidate[field]


# Vairāku lapu apstrāde
def get_all_pages(
    source,
    url,
    max_pages=MAX_PAGES,
    brand_names=None
):

    cars_by_url = {}
    visited_pages = set()

    page = 1

    while url and page <= max_pages:

        # Atkārtotu lapu novēršana
        if url in visited_pages:

            break

        visited_pages.add(url)

        time.sleep(DELAY)

        page_cars, next_page = get_cars(
            source,
            url,
            brand_names
        )

        new_count = 0

        # Sludinājumu dublikātu novēršana
        for car in page_cars:

            car_url = car["url"]
            if car_url in cars_by_url:
                _merge_car(cars_by_url[car_url], car)
            else:
                cars_by_url[car_url] = car
                new_count += 1

        print(
            f"{source}, {page}. lapa: "
            f"{new_count} automašīnas"
        )

        if not new_count:
            break
        url = next_page
        page += 1

    return list(cars_by_url.values())


# Datu saglabāšana CSV failā
def save_cars(cars):

    temp_file = CSV_FILE.with_suffix(".tmp")

    with open(
        temp_file,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=COLUMNS
        )

        writer.writeheader()
        writer.writerows(cars)

    temp_file.replace(CSV_FILE)

    print("Dati saglabāti failā cars.csv")


# Automašīnu datubāzes atjaunošana
class UpdateCancelled(Exception):
    """Atjaunošana pārtraukta, iepriekšējais CSV paliek neskarts."""


def update_database(max_pages=MAX_PAGES, progress=None, cancel=None):

    brands = get_brands()

    brand_names = get_brand_names(brands)

    # Datu avotu izveide
    sources = brands.copy()

    sources["Citas markas"] = urljoin(
        BASE_URL,
        "others/"
    )

    sources["Elektromobīļi"] = urljoin(
        BASE_URL,
        "electric-cars/"
    )

    all_cars = []

    # Sludinājumu vārdnīca pēc URL
    cars_by_url = {}

    duplicates = 0

    print("Marku skaits:", len(brands))
    print("Datu avotu skaits:", len(sources))

    for index, (source, url) in enumerate(sources.items(), 1):
        if cancel is not None and cancel.is_set():
            raise UpdateCancelled("Atjaunošana pārtraukta; iepriekšējā datubāze saglabāta.")
        if progress:
            progress(f"Atjaunošana: {index}/{len(sources)} — {source}")

        try:

            cars = get_all_pages(
                source,
                url,
                max_pages,
                brand_names
            )

            for car in cars:

                car_url = car["url"]

                if car_url not in cars_by_url:

                    cars_by_url[car_url] = car

                    all_cars.append(car)

                else:

                    duplicates += 1

                    _merge_car(cars_by_url[car_url], car)

        except requests.RequestException as error:

            print(f"Kļūda: {source}: {error}")
            print("Datubāze netika pārrakstīta")

            raise

    if not all_cars:
        raise ValueError("Nav atrasts neviens sludinājums. Datubāze netika pārrakstīta.")

    if cancel is not None and cancel.is_set():
        raise UpdateCancelled("Atjaunošana pārtraukta; iepriekšējā datubāze saglabāta.")
    save_cars(all_cars)

    print("Izlaisto dublikātu skaits:", duplicates)
    print("Kopējais automašīnu skaits:", len(all_cars))

    electric_count = sum(
        1 for car in all_cars
        if car["fuel"] == "electric"
    )

    print("Elektromobiļu skaits:", electric_count)

    unique_brands = {
        car["brand"]
        for car in all_cars
    }

    print(
        "Datubāzē esošo marku skaits:",
        len(unique_brands)
    )

    return all_cars


# Programmas izpilde
if __name__ == "__main__":

    update_database()
