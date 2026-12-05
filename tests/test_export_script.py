"""Offline test of scripts/export_from_bigquery.py: BigQuery's REST responses are faked, so no network or credentials are used.

It checks the parts that can go wrong without a live connection: the CSV layout (header, NULL -> empty cell, file names),
paging through a result, and waiting for a job that is not complete yet. It does not test authentication or the real API.
"""
import csv
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import export_from_bigquery as ex  # noqa: E402


def resp(payload):
    r = mock.Mock()
    r.json.return_value = payload
    r.raise_for_status.return_value = None
    return r


SCHEMA = {"fields": [{"name": "event_key"}, {"name": "event_name"}, {"name": "host_country_key"}]}


def row(*vals):
    return {"f": [{"v": v} for v in vals]}


class ExportTest(unittest.TestCase):
    def test_paging_and_pending_job(self):
        job = {"jobId": "j1"}
        post = resp({"jobComplete": False, "jobReference": job})
        polls = [
            resp({"jobComplete": True, "jobReference": job, "schema": SCHEMA, "rows": [row("1", "Meetup, Rome", None)], "pageToken": "p2"}),
            resp({"jobComplete": True, "jobReference": job, "schema": SCHEMA, "rows": [row("2", 'Say "hi"', "7")]}),
        ]
        with mock.patch.object(ex.requests, "post", return_value=post), mock.patch.object(ex.requests, "get", side_effect=polls), \
                mock.patch.object(ex.time, "sleep"):
            fields, rows = ex.run_query("proj", "US", "SELECT 1", {})
        self.assertEqual(fields, ["event_key", "event_name", "host_country_key"])
        self.assertEqual(rows, [["1", "Meetup, Rome", None], ["2", 'Say "hi"', "7"]])

    def test_main_writes_csv(self):
        job = {"jobId": "j1"}
        tables = resp({"tables": [{"tableReference": {"tableId": "Contribution type"}}, {"tableReference": {"tableId": "Event"}}]})
        query = resp({"jobComplete": True, "jobReference": job, "schema": SCHEMA, "rows": [row("1", "Meetup, Rome", None)]})
        with tempfile.TemporaryDirectory() as out, mock.patch.object(ex.requests, "get", return_value=tables), \
                mock.patch.object(ex.requests, "post", return_value=query), mock.patch.object(ex, "token", return_value="t"), \
                mock.patch.object(sys, "argv", ["x", "--project", "proj", "--out", out]):
            ex.main()
            self.assertEqual(sorted(os.listdir(out)), ["contribution_type.csv", "event.csv"])
            with open(os.path.join(out, "event.csv"), newline="", encoding="utf-8") as f:
                self.assertEqual(list(csv.reader(f)), [["event_key", "event_name", "host_country_key"], ["1", "Meetup, Rome", ""]])


if __name__ == "__main__":
    unittest.main()
