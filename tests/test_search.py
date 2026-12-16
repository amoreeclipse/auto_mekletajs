import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import scrapper
import search


def car(brand, model, price, fuel, mileage=None, volume=None):
    return dict(brand=brand, model=model, price=price, year=2015, fuel=fuel,
                mileage=mileage, engine_volume=volume, engine="-", url=f"https://www.ss.com/{model}")


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.cars = [car("BMW", "320", 8000, "petrol_or_gas", 98000, 2.0),
                     car("BMW", "530", 11000, "diesel", 130000, 3.0),
                     car("Tesla", "Model 3", 16000, "electric")]

    def test_numeric_and_brand_filters(self):
        self.assertEqual(search.filtre_autos(self.cars, {"marka": "bmw", "cena_max": 9000}), self.cars[:1])
        self.assertEqual(search.filtre_autos(self.cars, {"nobraukums_max": 150000}), self.cars[:2])
        self.assertEqual(search.filtre_autos(self.cars, {"volume_min": 3}), self.cars[1:2])

    def test_multi_model(self):
        self.assertEqual(search.filtre_autos(self.cars, {"modeli": ["320", "Model 3"]}), self.cars[::2])

    def test_fuel_candidates_and_exact_match(self):
        filters = {"fuel": "petrol_gas", "transmission": "Manuāla", "body_type": "Sedans"}
        self.assertEqual(search.filtre_autos(self.cars, filters), self.cars[:1])
        self.assertTrue(search.needs_details(self.cars[0], filters))
        self.assertFalse(search.details_match(self.cars[0], {"fuel": "petrol"}, filters))
        self.assertTrue(search.details_match(self.cars[0], {"fuel": "petrol_gas", "transmission": "Manuāla 6 ātrumi", "body_type": "Sedans"}, filters))
        self.assertFalse(search.details_match(self.cars[0], {"fuel": "petrol_gas"}, filters))
        self.assertEqual(search.filtre_autos(self.cars, {"fuel": "electric"}), self.cars[2:])

    def test_missing_sort_last(self):
        self.assertEqual(search.sort_cars(self.cars, "mileage", reverse=True), [self.cars[1], self.cars[0], self.cars[2]])

    def test_csv_old_and_new(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "cars.csv"
            for columns in (scrapper.COLUMNS[:7], scrapper.COLUMNS):
                with path.open("w", encoding="utf-8", newline="") as handle:
                    w = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
                    w.writeheader()
                    w.writerow(dict(self.cars[0], price=8000.50, engine="2.0"))
                result = search.load_cars(path)[0]
                self.assertEqual(result["price"], 8000.5)
                self.assertEqual(result["mileage"], 98000)
                self.assertEqual(result["fuel"], "petrol_or_gas")
                self.assertEqual(result["image_url"], "")

    def test_price(self):
        for raw, expected in (("4,000€", 4000), ("4 000,50€", 4000.5), ("4,000.50€", 4000.5)):
            self.assertEqual(scrapper.parse_price(raw), expected)
        with self.assertRaises(ValueError):
            scrapper.parse_price("4,00,00€")

    def test_thumbnail_and_canonical_url(self):
        url = "https://www.ss.com/msg/lv/transport/cars/bmw/320/test.html"
        html = f'<table><tr><td></td><td><img src="https://i.ss.com/pic.jpg"></td><td><a href="{url}?x=1">Ad</a></td><td>320</td><td>2015</td><td>2.0D</td><td>100000</td><td>8000 €</td></tr></table>'
        with patch.object(scrapper.requests, "get", return_value=Mock(text=html)):
            rows, _ = scrapper.get_cars("BMW", scrapper.BASE_URL)
        self.assertEqual(rows[0]["image_url"], "https://i.ss.com/pic.jpg")
        self.assertEqual(rows[0]["url"], url)

    def test_cancel_update_preserves_existing_file(self):
        import threading
        stop = threading.Event()
        stop.set()
        with TemporaryDirectory() as d:
            path = Path(d) / "cars.csv"
            path.write_text("old")
            with patch.object(scrapper, "CSV_FILE", path), patch.object(scrapper, "get_brands", return_value={}):
                with self.assertRaises(scrapper.UpdateCancelled):
                    scrapper.update_database(cancel=stop)
            self.assertEqual(path.read_text(), "old")
