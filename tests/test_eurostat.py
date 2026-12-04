"""Garanties réseau, unités complémentaires et préservation de l'export Eurostat."""

import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import requests

from ingestion.sources import eurostat


def response(status=200, body=b'{"value": {"0": 1}}', headers=None):
    result = requests.Response()
    result.status_code = status
    result._content = body
    result._content_consumed = True
    result.headers.update(headers or {})
    return result


class FetchTests(unittest.TestCase):
    def fetch(self):
        return eurostat.fetch_comext_data("01061100", "1", ["2025"], "FR", "M", [])

    def test_transient_errors_then_success(self):
        with (
            patch.object(
                eurostat.requests,
                "get",
                side_effect=[
                    requests.Timeout(),
                    requests.ConnectionError(),
                    response(503),
                    response(429),
                    response(),
                ],
            ) as get,
            patch.object(eurostat, "sleep") as sleep,
            patch.object(eurostat, "uniform", return_value=0),
        ):
            self.assertEqual(self.fetch(), {"value": {"0": 1}})
        self.assertEqual(get.call_count, 5)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [1, 2, 4, 8])

    def test_retry_exhaustion_raises(self):
        with (
            patch.object(
                eurostat.requests, "get", side_effect=requests.Timeout()
            ) as get,
            patch.object(eurostat, "sleep") as sleep,
            self.assertRaises(requests.Timeout),
        ):
            self.fetch()
        self.assertEqual(get.call_count, 5)
        self.assertEqual(sleep.call_count, 4)

    def test_permanent_error_and_invalid_json_fail_immediately(self):
        for reply, error in [
            (response(404), requests.HTTPError),
            (response(body=b"invalid"), requests.exceptions.JSONDecodeError),
        ]:
            with (
                self.subTest(error=error),
                patch.object(eurostat.requests, "get", return_value=reply) as get,
                patch.object(eurostat, "sleep") as sleep,
            ):
                with self.assertRaises(error):
                    self.fetch()
                get.assert_called_once()
                sleep.assert_not_called()

    def test_retry_after_seconds_and_http_date(self):
        future = datetime.now(UTC) + timedelta(seconds=120)
        with patch.object(eurostat, "uniform", return_value=0):
            self.assertEqual(
                eurostat.retry_delay(
                    1,
                    response(
                        429,
                        headers={
                            "Retry-After": "30",
                        },
                    ),
                ),
                30,
            )
            self.assertGreater(
                eurostat.retry_delay(
                    1,
                    response(
                        503,
                        headers={
                            "Retry-After": format_datetime(future, usegmt=True),
                        },
                    ),
                ),
                118,
            )
            self.assertEqual(
                eurostat.retry_delay(
                    2,
                    response(
                        503,
                        headers={
                            "Retry-After": "invalid",
                        },
                    ),
                ),
                2,
            )


class SupplementaryUnitTests(unittest.TestCase):
    # Un changement d'unité et un code sans unité, avec bornes de validité.
    cn = b"01061100\t01/01/2013\t31/12/2500\tPrimates\n01063980\t01/01/2013\t31/12/2500\tBirds\n"
    units = b"01061100\tPST\t01/01/2013\t31/12/2014\n01061100\t100_PST\t01/01/2015\t31/12/2500\n"

    def load(self, cn=None, units=None, products=None):
        with patch.object(
            eurostat.requests,
            "get",
            side_effect=[
                response(body=self.cn if cn is None else cn),
                response(body=self.units if units is None else units),
            ],
        ) as get:
            result = eurostat.load_supplementary_units(
                products or ["01061100", "01063980", "99999999"],
                ["2012-12", "2013-01", "2014-12", "2015-01", "2026-12"],
            )
        self.assertEqual(get.call_count, 2)
        return result

    def test_validity_dates_units_and_unknown_codes(self):
        units = self.load()
        self.assertIsNone(units["01061100", "2012-12"])
        self.assertEqual(units["01061100", "2013-01"], "p/st")
        self.assertEqual(units["01061100", "2014-12"], "p/st")
        self.assertEqual(units["01061100", "2015-01"], "100_PST")
        self.assertEqual(units["01061100", "2026-12"], "100_PST")
        self.assertEqual(units["01063980", "2026-12"], "NO_SU")
        self.assertIsNone(units["99999999", "2026-12"])
        self.assertTrue(
            all(value is None for value in self.load(products=["99999999"]).values())
        )
        expired = self.load(
            cn=self.cn.replace(b"31/12/2500\tBirds", b"31/12/2014\tBirds")
        )
        self.assertEqual(expired["01063980", "2014-12"], "NO_SU")
        self.assertIsNone(expired["01063980", "2015-01"])

    def test_parser_keeps_three_measures_and_unit_without_quantity(self):
        dimensions = {
            "freq": ["M"],
            "reporter": ["FR"],
            "partner": ["WORLD"],
            "product": ["01061100", "01063980", "99999999"],
            "flow": ["1"],
            "indicators": eurostat.INDICATORS,
            "time": ["2026-12"],
        }
        raw = {
            "version": "2.0",
            "class": "dataset",
            "id": list(dimensions),
            "size": [len(values) for values in dimensions.values()],
            "dimension": {
                key: {
                    "label": key.upper(),
                    "category": {
                        "index": {value: i for i, value in enumerate(values)},
                        "label": {value: value for value in values},
                    },
                }
                for key, values in dimensions.items()
            },
            "value": {"0": 0, "1": 1, "2": 2, "3": 20, "4": 3, "6": 30},
        }
        frame = eurostat.parse_jsonstat(raw, self.load())
        self.assertEqual(len(frame), 3)
        self.assertEqual(
            frame["unite_complementaire"].iloc[:2].tolist(), ["100_PST", "NO_SU"]
        )
        self.assertTrue(pd.isna(frame["unite_complementaire"].iloc[2]))
        self.assertEqual(frame["valeur_en_euros"].tolist(), [0, 20, 30])
        self.assertTrue(pd.isna(frame["quantite_complementaire"].iloc[1]))
        self.assertEqual(
            frame.columns.tolist(),
            [
                "FREQ",
                "REPORTER",
                "PARTNER",
                "PRODUCT",
                "FLOW",
                "TIME",
                "product_query",
                "flow_query",
                "unite_complementaire",
                "pays_dans_ue",
                *eurostat.MEASURE_COLUMNS,
                "api_updated",
            ],
        )

    def test_invalid_or_conflicting_reference_fails(self):
        with self.assertRaises(ValueError):
            self.load(cn=b"<html>Error</html>")
        with self.assertRaises(ValueError):
            self.load(units=b"")
        with self.assertRaisesRegex(ValueError, "incohérents"):
            self.load(units=self.units + b"01061100\tL\t01/01/2013\t31/12/2014\n")

    def test_reference_error_preserves_previous_export(self):
        with (
            patch.object(eurostat.requests, "get", return_value=response(503)),
            patch.object(eurostat, "fetch_comext_data") as fetch,
            patch.object(eurostat, "export_atomic") as export,
            self.assertRaises(requests.HTTPError),
        ):
            eurostat.run()
        fetch.assert_not_called()
        export.assert_not_called()


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.output = self.root / "last_version"
        self.archive = self.root / "archive"
        self.output.mkdir()
        self.csv = self.output / "commerce_eurostat_mensuel.csv"
        self.previous = b"value\n42\n"
        self.csv.write_bytes(self.previous)
        for name, value in [("OUTPUT_DIR", self.output), ("ARCHIVE_DIR", self.archive)]:
            patcher = patch.object(eurostat, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.df = pd.DataFrame({"value": [99]})

    def assert_previous_preserved(self):
        self.assertEqual(self.csv.read_bytes(), self.previous)
        self.assertEqual(list(self.root.glob(".eurostat-*.tmp")), [])

    def test_success_archives_old_and_publishes_new(self):
        self.assertEqual(eurostat.export_atomic(self.df), self.csv)
        self.assertEqual(pd.read_csv(self.csv)["value"].tolist(), [99])
        archives = list(self.archive.glob("archive_*/*.csv"))
        self.assertEqual(len(archives), 1)
        self.assertEqual(archives[0].read_bytes(), self.previous)
        self.assertEqual(list(self.root.glob(".eurostat-*.tmp")), [])

    def test_partial_write_preserves_previous(self):
        def partial_write(file, **kwargs):
            file.write("partial")
            raise OSError("disk full")

        with (
            patch.object(self.df, "to_csv", side_effect=partial_write),
            self.assertRaises(OSError),
        ):
            eurostat.export_atomic(self.df)
        self.assert_previous_preserved()
        self.assertFalse(self.archive.exists())

    def test_archive_or_replace_failure_preserves_previous(self):
        for target in ["shutil.copytree", "os.replace"]:
            with self.subTest(target=target):
                with (
                    patch(
                        f"ingestion.sources.eurostat.{target}", side_effect=OSError()
                    ),
                    self.assertRaises(OSError),
                ):
                    eurostat.export_atomic(self.df)
                self.assert_previous_preserved()

    def test_first_export_without_previous_version(self):
        self.csv.unlink()
        eurostat.export_atomic(self.df)
        self.assertEqual(pd.read_csv(self.csv)["value"].tolist(), [99])
        self.assertFalse(self.archive.exists())


if __name__ == "__main__":
    unittest.main()
