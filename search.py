"""Sludinājumu ielāde, filtrēšana un kārtošana (bez grafiskās saskarnes)."""
import csv
from pathlib import Path

CSV_FILE = Path(__file__).parent / "cars.csv"
FUEL_LABELS = {
    "petrol": "Benzīns", "petrol_gas": "Benzīns/gāze",
    "petrol_or_gas": "Benzīns vai benzīns/gāze (neprecizēts)",
    "diesel": "Dīzelis", "hybrid": "Hibrīds", "electric": "Elektro",
    "unknown": "Nav norādīts",
}


def load_cars(path=CSV_FILE):
    """CSV skaitļus atjauno kā skaitļus; vecākiem failiem attēls nav obligāts."""
    from scrapper import parse_engine, is_equipment
    cars = []
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not {"brand", "model", "year", "price", "engine", "mileage", "url"} <= set(reader.fieldnames or []):
            raise ValueError("Nederīga cars.csv struktūra")
        for row in reader:
            try:
                if is_equipment(row.get("brand"), row.get("model")):
                    continue
                for key in ("year", "mileage"):
                    row[key] = int(row[key]) if row[key] else None
                row["price"] = float(row["price"]) if row["price"] else None
                if row["price"] is not None and row["price"].is_integer():
                    row["price"] = int(row["price"])
                if row["price"] is None or not row["url"]:
                    continue
                fuel, volume = parse_engine(row["engine"] or "")
                row["fuel"] = row.get("fuel") or fuel
                raw = row.get("engine_volume")
                row["engine_volume"] = float(raw) if raw else volume
                row["image_url"] = row.get("image_url") or ""
            except (ValueError, TypeError):
                continue
            cars.append(row)
    return cars


def fuel_candidate(car, fuel):
    """Vai saraksta informācija pieļauj izvēlēto degvielas veidu?"""
    actual = car.get("fuel", "unknown")
    if not fuel:
        return True
    if fuel == "petrol_or_gas":
        return actual in ("petrol_or_gas", "petrol", "petrol_gas")
    return actual == fuel or (fuel in ("petrol", "petrol_gas") and actual == "petrol_or_gas")


def filtre_autos(auto_saraksts, filtri):
    """Vispirms izmanto tikai lokālos CSV datus, bez tīkla pieprasījumiem."""
    rezultats = []
    for auto in auto_saraksts:
        marka = filtri.get("marka", "").casefold()
        modelis = filtri.get("modelis", "").casefold()
        modeli = filtri.get("modeli") or ()
        if marka and marka not in auto["brand"].casefold():
            continue
        if modeli and auto["model"].casefold() not in {m.casefold() for m in modeli}:
            continue
        if modelis and modelis not in auto["model"].casefold():
            continue
        if not fuel_candidate(auto, filtri.get("fuel")):
            continue
        dzinejs = filtri.get("dzinejs", "").casefold()
        if dzinejs and dzinejs not in auto["engine"].casefold():
            continue
        checks = (("price", "cena_min", "cena_max"), ("year", "gads_min", "gads_max"),
                  ("mileage", None, "nobraukums_max"), ("engine_volume", "volume_min", "volume_max"))
        for key, low, high in checks:
            value = auto.get(key)
            lo, hi = filtri.get(low), filtri.get(high)
            if lo is not None and (value is None or value < lo):
                break
            if hi is not None and (value is None or value > hi):
                break
        else:
            rezultats.append(auto)
    return rezultats


def needs_details(car, filters):
    return bool(filters.get("transmission") or filters.get("body_type") or
                (filters.get("fuel") in ("petrol", "petrol_gas") and car.get("fuel") == "petrol_or_gas"))


def details_match(car, data, filters):
    """Nezināma vērtība nav apstiprināta atbilstība precīzam filtram."""
    fuel = filters.get("fuel")
    if fuel in ("petrol", "petrol_gas"):
        actual = data.get("fuel") if car.get("fuel") == "petrol_or_gas" else car.get("fuel")
        if actual != fuel:
            return False
    for key in ("transmission", "body_type"):
        expected = filters.get(key)
        if expected and expected.casefold() not in (data.get(key) or "").casefold():
            return False
    return True


def sort_cars(cars, key, reverse=False):
    """Trūkstošās vērtības paliek beigās abos kārtošanas virzienos."""
    present = [c for c in cars if c.get(key) not in (None, "")]
    missing = [c for c in cars if c.get(key) in (None, "")]
    def value(car):
        v = car[key]
        return v.casefold() if isinstance(v, str) else v
    return sorted(present, key=value, reverse=reverse) + missing
