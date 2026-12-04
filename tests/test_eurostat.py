"""Garanties réseau, unités complémentaires et préservation de l'export Eurostat."""

import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import py7zr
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
            patch.object(eurostat, "available_reporters", return_value=["FR"]),
            patch.object(eurostat, "sleep"),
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
        for target in ["shutil.copy2", "os.replace"]:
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

    def test_exports_and_archives_are_separate_per_dataset(self):
        second = self.output / eurostat.HS6.filename
        second.write_bytes(b"old hs6")
        eurostat.export_atomic(self.df, eurostat.HS6.filename)
        self.assertEqual(self.csv.read_bytes(), self.previous)
        self.assertEqual(pd.read_csv(second)["value"].tolist(), [99])
        archived = list(self.archive.glob("archive_*/*"))
        self.assertEqual([p.name for p in archived], [eurostat.HS6.filename])
        self.assertEqual(archived[0].read_bytes(), b"old hs6")


def cube(dataset, reporter="NO", values=None):
    dimensions = {
        "freq": ["M"],
        "reporter": [reporter],
        "partner": ["WORLD"],
        "product": [dataset.products[0]],
        "flow": ["1"],
        "indicators": list(dataset.measures),
        "time": ["2025-01"],
    }
    return {
        "version": "2.0",
        "class": "dataset",
        "id": list(dimensions),
        "size": [len(items) for items in dimensions.values()],
        "dimension": {
            key: {
                "label": key.upper(),
                "category": {
                    "index": {value: i for i, value in enumerate(items)},
                    "label": {value: value for value in items},
                },
            }
            for key, items in dimensions.items()
        },
        "value": values if values is not None else {"0": 1505654, "1": 685},
    }


class DatasetTests(unittest.TestCase):
    def test_discovery_includes_all_countries_and_excludes_aggregates(self):
        xml = b"""<Root xmlns="urn:test"><KeyValue id="reporter">
        <Value>FR</Value><Value>NO</Value><Value>GB</Value><Value>XI</Value>
        <Value>XS</Value><Value>XM</Value><Value>EU</Value><Value>EA</Value>
        <Value>EA21</Value><Value>EU27_2020</Value>
        </KeyValue></Root>"""
        with patch.object(
            eurostat.requests, "get", return_value=response(body=xml)
        ) as get:
            self.assertEqual(
                eurostat.available_reporters(eurostat.HS6),
                ["FR", "GB", "NO", "XI", "XM", "XS"],
            )
        self.assertIn("DS-059341", get.call_args.args[0])
        with (
            patch.object(
                eurostat.requests, "get", return_value=response(body=b"<Root/>")
            ),
            self.assertRaises(ValueError),
        ):
            eurostat.available_reporters(eurostat.HS6)

    def test_hs6_keeps_euros_kg_zero_and_missing_values(self):
        frame = eurostat.parse_jsonstat(cube(eurostat.HS6), {}, eurostat.HS6)
        self.assertEqual(frame["valeur_en_euros"].tolist(), [1505654])
        self.assertEqual(frame["quantite_en_kg"].tolist(), [685])
        self.assertEqual(frame["pays_dans_ue"].tolist(), [False])
        self.assertNotIn("unite_complementaire", frame)
        self.assertNotIn("quantite_complementaire", frame)
        frame = eurostat.parse_jsonstat(
            cube(eurostat.HS6, values={"0": 0}), {}, eurostat.HS6
        )
        self.assertEqual(frame["valeur_en_euros"].tolist(), [0])
        self.assertTrue(frame["quantite_en_kg"].isna().all())

    def test_membership_and_unexpected_indicators(self):
        self.assertFalse(eurostat.pays_dans_ue("XI", "2025-01"))
        self.assertFalse(eurostat.pays_dans_ue("NO", "2013-01"))
        self.assertFalse(eurostat.pays_dans_ue("HR", "2013-06"))
        self.assertTrue(eurostat.pays_dans_ue("HR", "2013-07"))
        self.assertTrue(eurostat.pays_dans_ue("GB", "2020-01"))
        self.assertFalse(eurostat.pays_dans_ue("GB", "2020-02"))
        with self.assertRaises(ValueError):
            eurostat.parse_jsonstat(cube(eurostat.CN8), {}, eurostat.HS6)

    def test_both_datasets_run_and_route_to_their_own_files(self):
        def fetch(*args, metrics, dataset):
            metrics["response_bytes"] = 100
            return cube(dataset, reporter=args[3])

        with (
            patch.object(eurostat, "DATASETS", (eurostat.CN8, eurostat.HS6)),
            patch.object(eurostat, "TIME", ["2025-01"]),
            patch.object(eurostat, "available_reporters", return_value=["FR", "NO"]),
            patch.object(
                eurostat, "load_supplementary_units", return_value={}
            ) as units,
            patch.object(eurostat, "fetch_comext_data", side_effect=fetch) as get,
            patch.object(
                eurostat, "export_atomic", return_value=Path(__file__)
            ) as export,
        ):
            eurostat.run()
        self.assertEqual(get.call_count, 4)
        units.assert_called_once()
        self.assertEqual(
            [call.args[1] for call in export.call_args_list],
            [dataset.filename for dataset in (eurostat.CN8, eurostat.HS6)],
        )
        for call in export.call_args_list:
            self.assertEqual(set(call.args[0]["reporter_query"]), {"FR", "NO"})

    def test_empty_or_failed_dataset_does_not_export(self):
        for result in [{"value": {}}, requests.Timeout()]:
            with (
                self.subTest(result=result),
                patch.object(eurostat, "TIME", ["2025-01"]),
                patch.object(eurostat, "available_reporters", return_value=["NO"]),
                patch.object(eurostat, "export_atomic") as export,
            ):

                def fetch(*args, metrics, result=result, **kwargs):
                    metrics["response_bytes"] = 0
                    if isinstance(result, Exception):
                        raise result
                    return result

                with (
                    patch.object(eurostat, "fetch_comext_data", side_effect=fetch),
                    self.assertRaises((RuntimeError, requests.Timeout)),
                ):
                    eurostat.run_dataset(eurostat.HS6)
                export.assert_not_called()


class BulkTests(unittest.TestCase):
    def archive(self):
        data = (
            "REPORTER,PARTNER,TRADE_TYPE,PRODUCT_NC,FLOW,STAT_PROCEDURE,SUPPL_UNIT,PERIOD,VALUE_EUR,QUANTITY_KG,QUANTITY_SUPPL_UNIT\n"
            "TR,FR,C,01063980,1,1,PST,202501,100,2,5\n"
            "TR,FR,C,01064900,1,1,NO_SU,202501,0,0,0\n"
            "GE,FR,C,010620XX,1,1,NO_SU,202501,999,20,0\n"
            "TR,FR,C,01063910,1,1,PST,202501,30,2,1\n"
        )
        buffer = BytesIO()
        with py7zr.SevenZipFile(buffer, "w") as archive:
            archive.writestr(data, "data.csv")
        return buffer.getvalue()

    def test_bulk_preserves_nc8_units_and_zero_excludes_broader_codes(self):
        frame = eurostat.read_bulk_nc8(self.archive(), eurostat.ENL)
        self.assertEqual(frame.product_code.tolist(), ["01063980", "01064900"])
        self.assertEqual(frame.valeur_en_euros.tolist(), [100, 0])
        self.assertEqual(frame.quantite_en_kg.tolist(), [2, 0])
        self.assertEqual(frame.unite_complementaire.tolist(), ["p/st", "NO_SU"])
        self.assertEqual(frame.time_period.tolist(), ["2025-01", "2025-01"])
        self.assertEqual(frame.quantite_complementaire.iloc[0], 5)
        self.assertTrue(pd.isna(frame.quantite_complementaire.iloc[1]))

    def test_monthly_archives_only_and_export_after_success(self):
        listing = b"full_enl202501.7z full_enl202552.7z full_enl201201.7z"
        with (
            patch.object(eurostat, "TIME", ["2025-01"]),
            patch.object(
                eurostat.requests,
                "get",
                side_effect=[response(body=listing), response(body=self.archive())],
            ) as get,
            patch.object(eurostat, "export_atomic") as export,
        ):
            eurostat.run_dataset(eurostat.ENL)
        self.assertEqual(get.call_count, 2)
        self.assertTrue(
            get.call_args.kwargs["params"]["file"].endswith("full_enl202501.7z")
        )
        self.assertEqual(export.call_args.args[1], eurostat.ENL.filename)
        with (
            patch.object(eurostat, "TIME", ["2025-01"]),
            patch.object(
                eurostat.requests,
                "get",
                side_effect=[response(body=listing), response(body=b"invalid archive")],
            ),
            patch.object(eurostat, "export_atomic") as export,
            self.assertRaises(py7zr.Bad7zFile),
        ):
            eurostat.run_dataset(eurostat.ENL)
        export.assert_not_called()


if __name__ == "__main__":
    unittest.main()
