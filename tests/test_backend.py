import csv
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import requests

import details
import scrapper


URL = "https://www.ss.com/msg/lv/transport/cars/bmw/320/test.html"
NOW = 100_000


def car(engine):
    fuel, volume = scrapper.parse_engine(engine)
    return dict(
        brand="BMW", model="320", year=2015, engine=engine, mileage=100_000,
        price=8000, url=URL, fuel=fuel, engine_volume=volume,
    )


class BackendTestCase(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(io.StringIO()))


class DatabaseTests(BackendTestCase):
    def test_empty_update_preserves_csv(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cars.csv"
            previous = b"previous database\n"
            path.write_bytes(previous)
            with (
                patch.object(scrapper, "CSV_FILE", path),
                patch.object(scrapper, "get_brands", return_value={}),
                patch.object(scrapper, "get_all_pages", return_value=[]),
            ):
                with self.assertRaisesRegex(ValueError, "Nav atrasts neviens sludinājums"):
                    scrapper.update_database()
            self.assertEqual(path.read_bytes(), previous)

    def test_update_merges_engine_as_unit_and_preserves_known_conflicts(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cars.csv"
            with (
                patch.object(scrapper, "CSV_FILE", path),
                patch.object(scrapper, "get_brands", return_value={"BMW": "first"}),
                patch.object(scrapper, "get_all_pages", side_effect=[
                    [car("-")], [car("2.0D")], [car("E")],
                ]),
            ):
                self.assertEqual(scrapper.update_database(), [car("2.0D")])
            rows = list(csv.reader(io.StringIO(path.read_text(encoding="utf-8"))))
            self.assertEqual(rows[0], scrapper.COLUMNS)
            self.assertEqual(len(rows[1]), len(scrapper.COLUMNS))

    def test_duplicates_between_pages_use_later_known_engine(self):
        with (
            patch.object(scrapper.time, "sleep"),
            patch.object(scrapper, "get_cars", side_effect=[
                ([car("-")], "second"), ([car("E")], None),
            ]),
        ):
            self.assertEqual(scrapper.get_all_pages("BMW", "first"), [car("E")])

    def test_tesla_row_with_engine_keeps_explicit_fuel(self):
        response = Mock(text=f"""
            <table><tr><td></td><td></td><td><a href="{URL}">Ad</a></td>
            <td>Example</td><td>2015</td><td>2.0H</td><td>100000</td><td>8000 €</td>
            </tr></table>
        """)
        with patch.object(scrapper.requests, "get", return_value=response):
            rows, _ = scrapper.get_cars("Tesla", scrapper.BASE_URL)
        self.assertEqual((rows[0]["engine"], rows[0]["fuel"], rows[0]["engine_volume"]),
                         ("2.0H", "hybrid", 2.0))

    def test_numeric_engine_is_provisional(self):
        self.assertEqual(scrapper.parse_engine("2.0"), ("petrol_or_gas", 2.0))
        for value in ("nan", "inf", "0D"):
            with self.subTest(value=value):
                self.assertEqual(scrapper.parse_engine(value), ("unknown", None))


class DetailsTests(BackendTestCase):
    def setUp(self):
        super().setUp()
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "cache.json"
        self.enterContext(patch.object(details, "CACHE_FILE", self.path))
        self.enterContext(patch.object(details.time, "time", return_value=NOW))
        response = Mock(text='<div id="tdo_31">New</div><div id="tdo_15">Benzīns/gāze</div>')
        self.request = self.enterContext(patch.object(details.requests, "get", return_value=response))
        self.old = {"model": "Old", "fuel": "petrol"}

    def seed(self, timestamp):
        self.path.write_text(json.dumps({URL: {"timestamp": timestamp, "data": self.old}}),
                             encoding="utf-8")

    def assert_fetched(self, **kwargs):
        result = details.get_details(URL, **kwargs)
        self.assertEqual(result["fuel"], "petrol_gas")
        self.request.assert_called_once_with(URL, timeout=15)
        self.assertEqual(details.load_cache()[URL], {"timestamp": NOW, "data": result})

    def test_fresh_entry_is_used_without_request(self):
        self.seed(NOW - details.CACHE_LIFETIME + 1)
        self.assertEqual(details.get_details(URL), self.old)
        self.request.assert_not_called()

    def test_entry_expires_at_ttl_boundary(self):
        self.seed(NOW - details.CACHE_LIFETIME)
        self.assert_fetched()

    def test_refresh_replaces_fresh_entry(self):
        self.seed(NOW)
        self.assert_fetched(refresh=True)

    def test_failed_refresh_preserves_cache(self):
        self.seed(NOW)
        previous = self.path.read_bytes()
        self.request.side_effect = requests.Timeout
        with self.assertRaises(requests.Timeout):
            details.get_details(URL, refresh=True)
        self.assertEqual(self.path.read_bytes(), previous)

    def test_invalid_cache_is_refetched(self):
        payloads = [None, [], 42, {URL: []}, {URL: {"data": self.old}},
                    {URL: {"timestamp": NOW}}, {URL: {"timestamp": NOW, "data": []}},
                    {URL: {"timestamp": NOW, "data": {}}}]
        payloads.extend(
            {URL: {"timestamp": stamp, "data": self.old}}
            for stamp in ("100000", True, float("nan"), float("inf"), NOW + 1)
        )
        for raw in [json.dumps(payload).encode() for payload in payloads] + [b"{", b"\xff"]:
            with self.subTest(raw=raw):
                self.path.write_bytes(raw)
                self.request.reset_mock()
                self.assert_fetched()

    def test_detail_fuel_distinguishes_petrol_and_gas(self):
        self.assertEqual(details.get_fuel("Benzīns"), "petrol")
        self.assertEqual(details.get_fuel("Benzīns/gāze"), "petrol_gas")
