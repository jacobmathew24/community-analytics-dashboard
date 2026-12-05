#!/usr/bin/env python3
"""Rebuild data/processed/*.csv from data/raw/*.csv with pandas.

Every function mirrors one SQL file in sql/ so the two routes can be compared:

    quarter_series.csv    <- sql/01_quarter_series.sql
    country_reach.csv     <- sql/02_country_reach.sql
    event_types.csv       <- sql/03_event_portfolio.sql (first query)
    organizers.csv        <- sql/03_event_portfolio.sql (second query)
    profile_changes.csv   <- sql/04_profile_changes.sql
    member_cube.csv       <- sql/05_member_cube.sql
    upcoming_events.csv   <- sql/06_upcoming_events.sql

Usage:  python scripts/build_processed.py [--raw data/raw] [--out data/processed]
Needs all of: date, event, member, country, department in data/raw (run scripts/export_from_bigquery.py first).
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

WINDOW_START = 20250401  # the Date table starts here; nothing earlier exists


def qlabel(key):
    """20250715 -> 'Q3 2025' (calendar quarters, same as Date.quarter_label)."""
    key = int(key)
    return f"Q{((key // 100) % 100 - 1) // 3 + 1} {key // 10000}"


def qsort(label):
    q, y = label.split()
    return int(y), int(q[1])


def iso(key):
    key = int(key)
    return f"{key // 10000:04d}-{(key // 100) % 100:02d}-{key % 100:02d}"


def round_half_away(x, digits):
    """ROUND() as BigQuery does it (half away from zero). pandas/numpy round half to even, which can differ on .5 cases."""
    x = np.asarray(x, dtype="float64")
    m = 10.0 ** digits
    return np.sign(x) * np.floor(np.abs(x) * m + 0.5 + 1e-9) / m + 0.0  # + 0.0 turns -0.0 into 0.0


def read(raw, name, **kw):
    return pd.read_csv(os.path.join(raw, f"{name}.csv"), **kw)


def _events_in_window(ev):
    return ev[(ev.is_upcoming_at_extract == 0) & (ev.event_start_date_key >= WINDOW_START)].copy()


# ---------------------------------------------------------------- quarter list and calendar
def quarter_calendar(date):
    """Quarter labels in order, with loaded and total days. Also checks Date.quarter_label against the key arithmetic."""
    d = date[date.date_key >= WINDOW_START].copy()
    derived = d.date_key.map(qlabel)
    if not (derived == d.quarter_label).all():
        raise ValueError("Date.quarter_label disagrees with calendar quarters derived from date_key")
    g = d.groupby("quarter_label").agg(loaded_days=("is_loaded", "sum"), days=("date_key", "size"))
    g = g.loc[sorted(g.index, key=qsort)]
    return g.astype(int)


# ---------------------------------------------------------------- events
def event_quarter_series(ev, quarters):
    e = _events_in_window(ev)
    e["quarter"] = e.event_start_date_key.map(qlabel)
    top = e[e.parent_event_key.isna()]  # a flagship event counts once; its sessions are children
    out = pd.DataFrame(index=pd.Index(quarters, name="quarter_label"))
    out["events"] = top.groupby("quarter").size()
    out["seats"] = e.groupby("quarter").capacity.sum()  # capacity of every row, so sessions carry the flagship seats
    for fmt, col in [("In-person", "seats_inperson"), ("Virtual", "seats_virtual"), ("Hybrid", "seats_hybrid")]:
        out[col] = e[e.event_format == fmt].groupby("quarter").capacity.sum()
    out["host_countries"] = top.groupby("quarter").host_country_key.nunique()
    return out.fillna(0).astype(int)


def event_portfolio(ev):
    e = _events_in_window(ev)
    t = e[e.event_type != "Flagship Event"]
    types = (t.groupby("event_type").agg(events=("event_key", "size"), seats=("capacity", "sum"), avg_seats=("capacity", "mean"))
             .reset_index().rename(columns={"event_type": "name"}))
    types["avg_seats"] = round_half_away(types.avg_seats, 1)
    types = types.sort_values(["avg_seats", "name"], ascending=[False, True]).reset_index(drop=True)  # name breaks ties
    top = e[e.parent_event_key.isna()]
    orgs = (top.groupby("organizer_type").size().rename("events").reset_index().rename(columns={"organizer_type": "name"})
            .sort_values(["events", "name"], ascending=[False, True]).reset_index(drop=True))  # name breaks ties
    return types, orgs


def event_country_counts(ev):
    e = _events_in_window(ev)
    e = e[e.parent_event_key.isna() & e.host_country_key.notna()]
    return e.groupby(e.host_country_key.astype(int)).size().rename("events")


def upcoming_events(ev, country):
    u = ev[ev.is_upcoming_at_extract == 1].merge(country[["country_key", "country_name"]], left_on="host_country_key",
                                                  right_on="country_key", how="left")
    u = u.sort_values("event_start_date_key")
    return pd.DataFrame({"event_id": u.event_id, "event_type": u.event_type, "host_city": u.host_city,
                         "country_name": u.country_name, "start_date": u.event_start_date_key.map(iso)}).reset_index(drop=True)


# ---------------------------------------------------------------- members
def member_quarter_series(mem, quarters):
    v1 = mem[mem.version_number == 1]
    legacy = int((v1.is_legacy_member == 1).sum())
    joined = (v1[v1.is_legacy_member == 0].effective_from_date_key.map(qlabel).value_counts()
              .reindex(quarters).fillna(0).astype(int))
    out = pd.DataFrame({"joined": joined, "members_end": legacy + joined.cumsum()})
    out.index.name = "quarter_label"
    return out


def profile_changes(mem, quarters):
    v1 = mem[mem.version_number == 1]
    v2 = mem[mem.version_number == 2]
    j = v1.merge(v2, on="member_id", suffixes=("_a", "_b"))
    j["quarter"] = j.effective_from_date_key_b.map(qlabel)
    same = ((j.country_key_a == j.country_key_b) & (j.department_key_a == j.department_key_b)
            & (j.level_key_a == j.level_key_b) & (j.segment_key_a == j.segment_key_b))
    j["level_changes"] = (j.level_key_a != j.level_key_b).astype(int)
    j["level_step_up_one"] = ((j.level_key_b - j.level_key_a) == 1).astype(int)
    j["legacy_members"] = (j.is_legacy_member_a == 1).astype(int)
    j["country_changes"] = (j.country_key_a != j.country_key_b).astype(int)
    j["no_tracked_change"] = same.astype(int)
    g = j.groupby("quarter")
    out = pd.DataFrame({"profile_changes": g.size()})
    for c in ["level_changes", "level_step_up_one", "legacy_members", "country_changes", "no_tracked_change"]:
        out[c] = g[c].sum()
    out = out.reindex(quarters).fillna(0).astype(int)
    out.index.name = "quarter_label"
    return out


def member_cube(mem, country, dept, quarters):
    v1 = mem[mem.version_number == 1][["member_id", "is_legacy_member", "effective_from_date_key"]]
    cur = mem[mem.is_current == 1][["member_id", "country_key", "department_key", "level_key"]]
    j = cur.merge(v1, on="member_id")
    j["cohort"] = j.effective_from_date_key.map(qlabel).where(j.is_legacy_member == 0, "legacy")
    j = j.merge(country[["country_key", "country_code"]], on="country_key").merge(dept[["department_key", "department_group"]], on="department_key")
    cube = j.groupby(["country_code", "department_group", "level_key", "cohort"]).size().unstack(fill_value=0)
    cube = cube.reindex(columns=["legacy"] + list(quarters), fill_value=0)
    cube.columns = [c if c == "legacy" else c.lower().replace(" ", "_") for c in cube.columns]
    return cube.reset_index().sort_values(["country_code", "department_group", "level_key"]).reset_index(drop=True)


def country_reach(mem, ev, country):
    members = mem[mem.is_current == 1].groupby("country_key").size().rename("members")
    df = (country.set_index("country_key")[["country_name", "country_code"]].join(members, how="inner")
          .join(event_country_counts(ev)))
    df["events"] = df.events.fillna(0).astype(int)
    df = df.reset_index(drop=True)
    return add_shares(df)


def add_shares(df):
    """Share of members and share of events by country, and the gap between them in percentage points.
    Input needs country_name, country_code, members, events. Rounded to 2 dp like the SQL; ties sort by name so the order is stable."""
    tm, te = df.members.sum(), df.events.sum()
    df = df.copy()
    df["member_share_pct"] = round_half_away(100 * df.members / tm, 2)
    df["event_share_pct"] = round_half_away(100 * df.events / te, 2)
    df["gap_pp"] = round_half_away(100 * df.members / tm - 100 * df.events / te, 2)
    return df.sort_values(["gap_pp", "country_name"], ascending=[False, True]).reset_index(drop=True)[
        ["country_name", "country_code", "members", "events", "member_share_pct", "event_share_pct", "gap_pp"]]


# ---------------------------------------------------------------- everything
def build_all(raw):
    date, ev, mem = read(raw, "date"), read(raw, "event"), read(raw, "member")
    country = read(raw, "country", keep_default_na=False)
    dept = read(raw, "department", keep_default_na=False)
    cal = quarter_calendar(date)
    quarters = list(cal.index)
    qs = cal.join(member_quarter_series(mem, quarters)).join(event_quarter_series(ev, quarters))
    qs = qs[["loaded_days", "days", "joined", "members_end", "events", "seats", "seats_inperson", "seats_virtual",
             "seats_hybrid", "host_countries"]].reset_index()
    types, orgs = event_portfolio(ev)
    return {
        "quarter_series": qs,
        "country_reach": country_reach(mem, ev, country),
        "event_types": types,
        "organizers": orgs,
        "profile_changes": profile_changes(mem, quarters).reset_index(),
        "member_cube": member_cube(mem, country, dept, quarters),
        "upcoming_events": upcoming_events(ev, country),
    }


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=os.path.join(here, "..", "data", "raw"))
    ap.add_argument("--out", default=os.path.join(here, "..", "data", "processed"))
    a = ap.parse_args()
    missing = [n for n in ("date", "event", "member", "country", "department") if not os.path.exists(os.path.join(a.raw, f"{n}.csv"))]
    if missing:
        sys.exit(f"Missing in {a.raw}: {', '.join(m + '.csv' for m in missing)}. Run scripts/export_from_bigquery.py first.")
    os.makedirs(a.out, exist_ok=True)
    for name, df in build_all(a.raw).items():
        df.to_csv(os.path.join(a.out, f"{name}.csv"), index=False, lineterminator="\n")
        print(f"{name:<18}{len(df):>5} rows")


if __name__ == "__main__":
    main()
