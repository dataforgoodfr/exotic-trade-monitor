"""Garanties de reprise réseau et de préservation du dernier export Eurostat."""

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
