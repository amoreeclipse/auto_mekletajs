import requests
import json
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from bs4 import BeautifulSoup


CACHE_FILE = Path(__file__).parent / "cache.json"
CACHE_LIFETIME = 24 * 60 * 60


# Kešatmiņas ielāde
def load_cache():

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file:
            cache = json.load(file)

    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
        return {}

    return cache if isinstance(cache, dict) else {}


# Kešatmiņas saglabāšana
def save_cache(cache):

    temp_file = CACHE_FILE.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(cache, file, indent=4, ensure_ascii=False)

    temp_file.replace(CACHE_FILE)


# Parametra iegūšana pēc HTML identifikatora
def get_value(soup, element_id):

    element = soup.find(id=element_id)

    if element is None:
        return None

    return element.get_text(" ", strip=True)


# Krāsas koda iegūšana
def get_color_hex(soup):

    color = soup.find(id="tdo_17")

    if color is None:
        return None

    element = color.find(class_="ads_color_opt")

    if element is None:
        return None

    style = element.get("style", "")

    for part in style.split(";"):

        if part.strip().startswith("background-color:"):
            return part.split(":", 1)[1].strip()

    return None


# Sludinājuma foto. Vispirms meklē pilna izmēra saiti, tad galerijas attēlu.
def get_photo_url(soup, page_url):
    def valid(value):
        if not value:
            return None
        url = urljoin(page_url, value)
        parts = urlsplit(url)
        host = parts.hostname or ""
        if (parts.scheme in ("http", "https") and
                (host.endswith(".ss.com") or host.endswith(".ss.lv")) and
                parts.path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) and
                ("/gallery/" in parts.path.lower() or host.startswith("i."))):
            return url
        return None

    for element in soup.select('#pic_dv a[href], a[id^="pic_"][href], a[href*="/gallery/"]'):
        url = valid(element.get("href"))
        if url:
            return url
    for element in soup.select('#pic_dv img, img[id^="pic_"], img[src*="/gallery/"], img[data-src*="/gallery/"]'):
        url = valid(element.get("data-src") or element.get("src"))
        if url:
            return url
    meta = soup.find("meta", property="og:image")
    return valid(meta.get("content")) if meta else None


# Degvielas veida noteikšana
def get_fuel(engine):

    if not engine:
        return "unknown"

    engine = engine.lower()

    if "hibrīd" in engine:
        return "hybrid"

    elif "benzīn" in engine and "gāz" in engine:
        return "petrol_gas"

    elif "elektr" in engine:
        return "electric"

    elif "dīzel" in engine:
        return "diesel"

    elif "benzīn" in engine:
        return "petrol"

    return "unknown"


# Automašīnas aprīkojuma iegūšana
def get_equipment(soup):

    equipment = {}

    columns = soup.find_all("td", class_="auto_c_column")

    category = None

    for column in columns:

        elements = column.find_all(
            ["div", "b"], recursive=False
        )

        for element in elements:

            classes = element.get("class", [])

            if "auto_c_head" in classes:

                category = element.get_text(strip=True)

                if category not in equipment:
                    equipment[category] = []

            elif "auto_c" in classes and category:

                option = element.get_text(strip=True)

                if option not in equipment[category]:
                    equipment[category].append(option)

    return equipment


# Derīgs kešatmiņas ieraksts (arī filtrēšanai bez tīkla).
def get_cached_details(url, cache=None):
    cached = (load_cache() if cache is None else cache).get(url)
    if isinstance(cached, dict):
        timestamp = cached.get("timestamp")
        data = cached.get("data")
        now = time.time()
        if (
            type(timestamp) in (int, float)
            and now - CACHE_LIFETIME < timestamp <= now
            and isinstance(data, dict)
            and isinstance(data.get("model"), str)
            and data["model"].strip()
            and data.get("fuel") in (
                "unknown", "electric", "diesel", "hybrid", "petrol", "petrol_gas"
            )
        ):
            return data
    return None


# Detalizētas informācijas iegūšana
def get_details(url, refresh=False):
    cache = load_cache()
    if not refresh:
        data = get_cached_details(url, cache)
        if data is not None:
            print("Dati iegūti no kešatmiņas")
            return data

    # Datu iegūšana no interneta
    response = requests.get(url, timeout=15)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    model = get_value(soup, "tdo_31")

    if not model:
        raise ValueError("Sludinājums nav pieejams")

    engine = get_value(soup, "tdo_15")
    mileage = get_value(soup, "tdo_16")

    # Nobraukuma pārveidošana par skaitli
    try:
        mileage = int("".join(mileage.split()))

    except (ValueError, AttributeError):
        mileage = None

    fuel = get_fuel(engine)

    # Tesla elektromobiļu pārbaude
    if fuel == "unknown" and "/cars/tesla/" in url:
        fuel = "electric"

    details = {
        "model": model,
        "production_date": get_value(soup, "tdo_18"),
        "engine": engine,
        "fuel": fuel,
        "transmission": get_value(soup, "tdo_35"),
        "mileage_exact": mileage,
        "color": get_value(soup, "tdo_17"),
        "color_hex": get_color_hex(soup),
        "body_type": get_value(soup, "tdo_32"),
        "inspection": get_value(soup, "tdo_223"),
        "equipment": get_equipment(soup),
        "photo_url": get_photo_url(soup, url),
        "url": url
    }

    # Datu ierakstīšana kešatmiņā
    cache[url] = {
        "timestamp": time.time(),
        "data": details
    }

    save_cache(cache)

    print("Dati iegūti no interneta")

    return details


# Programmas pārbaude
if __name__ == "__main__":

    url = "https://www.ss.com/msg/lv/transport/cars/bmw/320/gkjgl.html"

    details = get_details(url)

    print(json.dumps(details, indent=4, ensure_ascii=False))
