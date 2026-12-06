#!/usr/bin/env python3
"""Check that every number in the dashboard can be reproduced from the data in this repository.

    python scripts/verify.py

Four groups of checks. Each prints PASS, FAIL or SKIP; the exit code is 1 if anything FAILs.

  1. Raw tables         row counts and the structural facts the metric definitions rely on.
  2. Processed tables   internal consistency (totals that must agree between files) and, from data/raw/event.csv
                        alone, an independent recomputation of every event-derived figure.
  3. Member-derived     a full rebuild of data/processed from data/raw with pandas, compared with the committed
                        files (which come from the SQL in BigQuery). Needs data/raw/member.csv and date.csv.
                        SKIPPED if either is absent, and a SKIP means "not verified", not "fine".
  4. Dashboard          dashboard/data.js is exactly what the processed tables produce, and the SQL printed in
                        dashboard/index.html is exactly sql/01 to sql/06.
"""
import os
import sys
import tempfile

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import build_dashboard_data as bdd  # noqa: E402
import build_processed as bp  # noqa: E402

RAW, PROC = os.path.join(ROOT, "data", "raw"), os.path.join(ROOT, "data", "processed")
DASH = os.path.join(ROOT, "dashboard")
results = []


def record(status, name, detail=""):
    results.append((status, name))
    print(f"  {status:<5}{name}" + (f"  ({detail})" if detail else ""))


def check(name, cond, detail=""):
    record("PASS" if cond else "FAIL", name, "" if cond else detail)


def skip(name, why):
    record("SKIP", name, why)


def raw_path(n):
    return os.path.join(RAW, f"{n}.csv")


def proc(n):
    return pd.read_csv(os.path.join(PROC, f"{n}.csv"), keep_default_na=False)


def frames_equal(a, b):
    try:
        pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True), check_dtype=False, rtol=1e-9, atol=1e-9)
        return True, ""
    except AssertionError as e:
        return False, str(e).splitlines()[0][:160]


# ------------------------------------------------------------------ 1. raw tables
def raw_tables():
    print("1. Raw tables")
    expected = {"channel": 7, "contribution_type": 8, "department": 12, "program": 2, "country": 28, "event": 141,
                "date": 548, "member": 9573}
    for name, n in expected.items():
        if not os.path.exists(raw_path(name)):
            skip(f"{name}.csv has {n} rows", "file not in data/raw (run scripts/export_from_bigquery.py)")
            continue
        got = len(pd.read_csv(raw_path(name), keep_default_na=False))
        check(f"{name}.csv has {n} rows", got == n, f"found {got}")

    ev = pd.read_csv(raw_path("event"))
    country = pd.read_csv(raw_path("country"), keep_default_na=False)
    program = pd.read_csv(raw_path("program"))
    check("event_key is unique", ev.event_key.is_unique)
    check("every parent_event_key points at an existing event", ev.parent_event_key.dropna().isin(ev.event_key).all())
    check("every host_country_key exists in Country", ev.host_country_key.dropna().astype(int).isin(country.country_key).all())
    check("every organizer_program_key exists in Program", ev.organizer_program_key.dropna().astype(int).isin(program.program_key).all())
    check("virtual events have no host country, all others have one",
          ev[ev.event_format == "Virtual"].host_country_key.isna().all() and ev[ev.event_format != "Virtual"].host_country_key.notna().all())
    flag = ev[ev.event_type == "Flagship Event"]
    check("3 flagship events, all with capacity 0", len(flag) == 3 and (flag.capacity == 0).all(), f"{len(flag)} found")
    sess = ev[ev.event_type == "Flagship Session"]
    check("15 flagship sessions, all children of a flagship event", len(sess) == 15 and sess.parent_event_key.isin(flag.event_key).all())
    check("only flagship sessions have a parent event", ev[ev.parent_event_key.notna()].event_type.eq("Flagship Session").all())
    check("exactly 1 upcoming event (EV-0141)", ev.is_upcoming_at_extract.sum() == 1 and ev[ev.is_upcoming_at_extract == 1].event_id.iloc[0] == "EV-0141")
    check("no event starts before 2025-04-01", (ev.event_start_date_key >= bp.WINDOW_START).all())
    check("capacity is never missing", ev.capacity.notna().all())


# ------------------------------------------------------------------ 2. processed tables
def processed_tables():
    print("2. Processed tables")
    qs, pc, cube = proc("quarter_series"), proc("profile_changes"), proc("member_cube")
    cr, et, og = proc("country_reach"), proc("event_types"), proc("organizers")
    q = list(qs.quarter_label)

    check("quarters are the six calendar quarters Q2 2025 to Q3 2026",
          q == ["Q2 2025", "Q3 2025", "Q4 2025", "Q1 2026", "Q2 2026", "Q3 2026"])
    check("only the last quarter is partly loaded", (qs.loaded_days == qs.days).iloc[:-1].all() and qs.loaded_days.iloc[-1] < qs.days.iloc[-1])
    legacy = int(cube.legacy.sum())
    check("members at quarter end = legacy + cumulative joined",
          list(qs.members_end) == [legacy + int(x) for x in qs.joined.cumsum()])
    check("member cube columns add up to the quarter series",
          list(cube[[c.lower().replace(" ", "_") for c in q]].sum()) == list(qs.joined))
    check("member cube total = members at the last quarter end", int(cube.drop(columns=["country_code", "department_group", "level_key"]).to_numpy().sum()) == qs.members_end.iloc[-1])
    check("country_reach members add up to the same total", cr.members.sum() == qs.members_end.iloc[-1])
    check("profile changes = member rows - distinct members (9,573 - 9,100)", pc.profile_changes.sum() == 9573 - qs.members_end.iloc[-1])
    check("every level change is a step of exactly +1 (the dashboard says so)", (pc.level_step_up_one == pc.level_changes).all())
    check("no member changed country (the dashboard says so)", (pc.country_changes == 0).all())
    check("level changes and 'no tracked change' never overlap",
          (pc.level_changes + pc.no_tracked_change <= pc.profile_changes).all())
    check("seats = in-person + virtual + hybrid", (qs.seats == qs.seats_inperson + qs.seats_virtual + qs.seats_hybrid).all())
    check("event types add up to the same seats as the quarter series", et.seats.sum() == qs.seats.sum())
    check("event types = top-level events + flagship sessions - flagship events", et.events.sum() == qs.events.sum() + 15 - 3)
    check("organisers add up to top-level events", og.events.sum() == qs.events.sum())
    check("country_reach events = top-level events with a host country (not virtual)", cr.events.sum() == 73)

    # independent recomputation from the raw event table
    ev = bp.read(RAW, "event")
    country = bp.read(RAW, "country", keep_default_na=False)
    got = bp.event_quarter_series(ev, q).reset_index()
    want = qs[["quarter_label", "events", "seats", "seats_inperson", "seats_virtual", "seats_hybrid", "host_countries"]]
    ok, why = frames_equal(got, want)
    check("quarter_series event columns recomputed from event.csv", ok, why)

    types, orgs = bp.event_portfolio(ev)
    ok, why = frames_equal(types, et)
    check("event_types.csv recomputed from event.csv", ok, why)
    ok, why = frames_equal(orgs, og)
    check("organizers.csv recomputed from event.csv", ok, why)

    ok, why = frames_equal(bp.upcoming_events(ev, country), proc("upcoming_events"))
    check("upcoming_events.csv recomputed from event.csv", ok, why)

    # country_reach: events from the raw table, members as exported; shares recomputed with BigQuery-style rounding
    counts = bp.event_country_counts(ev)
    code_by_key = country.set_index("country_key").country_code
    by_code = pd.Series(counts.values, index=counts.index.map(code_by_key))
    check("country_reach events recomputed from event.csv", (cr.set_index("country_code").events == by_code.reindex(cr.country_code).fillna(0).astype(int).values).all())
    ok, why = frames_equal(bp.add_shares(cr[["country_name", "country_code", "members", "events"]]), cr)
    check("country_reach shares and gaps recomputed (2 dp, same order)", ok, why)


# ------------------------------------------------------------------ 3. member-derived
def member_derived():
    print("3. Member-derived tables (full rebuild from raw)")
    need = [n for n in ("member", "date") if not os.path.exists(raw_path(n))]
    if need:
        skip("rebuild quarter_series, profile_changes, member_cube, country_reach from raw",
             f"{', '.join(n + '.csv' for n in need)} not in data/raw: members at quarter end, profile changes, cube and member counts are NOT verified here")
        return
    built = bp.build_all(RAW)
    for name, df in built.items():
        disk = proc(name)
        ok, why = frames_equal(df, disk)
        check(f"{name}.csv rebuilt from raw matches the committed file", ok, why)


# ------------------------------------------------------------------ 4. dashboard
def dashboard():
    print("4. Dashboard")
    with open(os.path.join(DASH, "data.js"), encoding="utf-8") as f:
        have = f.read()
    check("dashboard/data.js is exactly what the processed tables produce", have == bdd.render(PROC),
          "run: python scripts/build_dashboard_data.py")
    with open(os.path.join(DASH, "index.html"), encoding="utf-8") as f:
        page = f.read()
    check("SQL shown in dashboard/index.html is exactly sql/01 to sql/06",
          bdd.embedded_sql(page) == bdd.sql_text(os.path.join(ROOT, "sql")), "run: python scripts/build_dashboard_data.py")
    check("dashboard/index.html loads data.js", '<script src="data.js"></script>' in page)


def main():
    raw_tables()
    processed_tables()
    member_derived()
    dashboard()
    counts = {s: sum(1 for r in results if r[0] == s) for s in ("PASS", "FAIL", "SKIP")}
    print(f"\n{counts['PASS']} passed, {counts['FAIL']} failed, {counts['SKIP']} skipped")
    if counts["SKIP"]:
        print("Skipped checks are NOT verified. Add data/raw/member.csv and date.csv (scripts/export_from_bigquery.py) to run them.")
    sys.exit(1 if counts["FAIL"] else 0)


if __name__ == "__main__":
    main()
