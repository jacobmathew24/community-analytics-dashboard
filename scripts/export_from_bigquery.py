#!/usr/bin/env python3
"""Export every table of the BigQuery dataset P1 to data/raw/*.csv.

Usage:
    python scripts/export_from_bigquery.py --project YOUR_PROJECT_ID [--dataset P1] [--location US]

Authentication: uses `gcloud auth print-access-token` (run `gcloud auth login` first),
or the CLOUDSDK_AUTH_ACCESS_TOKEN environment variable if it is set.
Only the `requests` package is needed.
"""
import argparse, csv, os, re, subprocess, sys, time
import requests

API = "https://bigquery.googleapis.com/bigquery/v2"


def token():
    t = os.environ.get("CLOUDSDK_AUTH_ACCESS_TOKEN")
    if t:
        return t
    return subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()


def run_query(project, location, sql, headers):
    body = {"query": sql, "useLegacySql": False, "location": location, "maxResults": 10000, "timeoutMs": 60000}
    r = requests.post(f"{API}/projects/{project}/queries", headers=headers, json=body, timeout=120)
    r.raise_for_status()
    res = r.json()
    while not res.get("jobComplete"):
        time.sleep(1)
        job = res["jobReference"]
        res = requests.get(f"{API}/projects/{project}/queries/{job['jobId']}", headers=headers,
                           params={"location": location, "maxResults": 10000}, timeout=120).json()
    fields = [f["name"] for f in res["schema"]["fields"]]
    rows = res.get("rows", [])
    job = res["jobReference"]
    while res.get("pageToken"):
        res = requests.get(f"{API}/projects/{project}/queries/{job['jobId']}", headers=headers,
                           params={"location": location, "maxResults": 10000, "pageToken": res["pageToken"]}, timeout=120).json()
        rows += res.get("rows", [])
    return fields, [[c["v"] for c in r["f"]] for r in rows]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--dataset", default="P1")
    ap.add_argument("--location", default="US", help="location the dataset reports (US for P1)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "data", "raw"))
    a = ap.parse_args()
    headers = {"Authorization": f"Bearer {token()}"}
    r = requests.get(f"{API}/projects/{a.project}/datasets/{a.dataset}/tables", headers=headers, timeout=60)
    r.raise_for_status()
    tables = [t["tableReference"]["tableId"] for t in r.json()["tables"]]
    os.makedirs(a.out, exist_ok=True)
    for t in sorted(tables):
        fields, rows = run_query(a.project, a.location, f"SELECT * FROM `{a.project}.{a.dataset}.{t}`", headers)
        fname = re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_") + ".csv"
        with open(os.path.join(a.out, fname), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(fields)
            w.writerows([["" if v is None else v for v in row] for row in rows])
        print(f"{t:<18} {len(rows):>6} rows -> data/raw/{fname}")


if __name__ == "__main__":
    sys.exit(main())
