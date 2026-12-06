"""Tests of the pandas logic in scripts/build_processed.py on a SYNTHETIC fixture.

Why this exists: scripts/verify.py shows that the pandas rebuild matches the SQL output on the real data, but it cannot say
whether either one matches the written metric definitions. These tests run the same functions on six invented members
whose expected results are worked out by hand in the comments, so the logic is checked against the definitions, with edge
cases the real data may not contain (a level jump of 2, a version that repeats every field, a partial quarter).

Run:  python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_processed as bp  # noqa: E402

QUARTERS = ["Q2 2025", "Q3 2025", "Q4 2025", "Q1 2026", "Q2 2026", "Q3 2026"]


def make_date():
    """Every day from 2025-04-01 to 2026-09-30; days up to 2026-09-17 are loaded (as in the real Date table)."""
    d = pd.DataFrame({"date": pd.date_range("2025-04-01", "2026-09-30")})
    d["date_key"] = d.date.dt.strftime("%Y%m%d").astype(int)
    d["quarter_label"] = "Q" + d.date.dt.quarter.astype(str) + " " + d.date.dt.year.astype(str)  # independent of bp.qlabel
    d["is_loaded"] = (d.date <= "2026-09-17").astype(int)
    return d[["date_key", "date", "quarter_label", "is_loaded"]]


COUNTRY = pd.DataFrame({"country_key": [1, 2, 3], "country_code": ["DE", "FR", "GB"], "country_name": ["Germany", "France", "United Kingdom"]})
DEPT = pd.DataFrame({"department_key": [1, 2], "department_group": ["Technology", "Services"]})

COLS = ["member_id", "version_number", "is_current", "is_legacy_member", "effective_from_date_key", "country_key",
        "department_key", "level_key", "segment_key"]
MEMBER = pd.DataFrame([
    # M1 legacy; level 2 -> 3 on 2025-08-15 (Q3 2025): a +1 level step
    ["M1", 1, 0, 1, 20250401, 1, 1, 2, 1], ["M1", 2, 1, 1, 20250815, 1, 1, 3, 1],
    # M2 legacy, never changes
    ["M2", 1, 1, 1, 20250401, 2, 2, 1, 1],
    # M3 joins 2025-05-10 (Q2 2025), never changes
    ["M3", 1, 1, 0, 20250510, 1, 1, 2, 1],
    # M4 joins 2026-09-01 (Q3 2026); second version on 2026-09-10 repeats every tracked field
    ["M4", 1, 0, 0, 20260901, 1, 2, 4, 1], ["M4", 2, 1, 0, 20260910, 1, 2, 4, 1],
    # M5 joins 2025-10-02 (Q4 2025); department 1 -> 2 on 2026-02-01 (Q1 2026), level unchanged
    ["M5", 1, 0, 0, 20251002, 2, 1, 1, 1], ["M5", 2, 1, 0, 20260201, 2, 2, 1, 1],
    # M6 joins 2025-12-31 (Q4 2025); level 5 -> 7 on 2026-03-31 (Q1 2026): a level change, but not a +1 step
    ["M6", 1, 0, 0, 20251231, 3, 2, 5, 1], ["M6", 2, 1, 0, 20260331, 3, 2, 7, 1],
], columns=COLS)

EVENT_COLS = ["event_key", "event_id", "event_type", "event_format", "host_country_key", "host_city", "event_start_date_key",
              "capacity", "parent_event_key", "organizer_type", "is_upcoming_at_extract"]
N = np.nan
EVENT = pd.DataFrame([
    [1, "E1", "Meetup", "In-person", 1, "Berlin", 20250501, 100, N, "Community team", 0],
    [2, "E2", "Webinar", "Virtual", N, "Online", 20250502, 500, N, "Champions-led", 0],
    [3, "E3", "Meetup", "In-person", 2, "Paris", 20250703, 50, N, "Community team", 0],
    [4, "E4", "Flagship Event", "Hybrid", 1, "Berlin", 20251101, 0, N, "Mentors-led", 0],
    [5, "E5", "Flagship Session", "In-person", 1, "Berlin", 20251101, 200, 4, "Mentors-led", 0],
    [6, "E6", "Flagship Session", "Hybrid", 1, "Berlin", 20251102, 300, 4, "Mentors-led", 0],
    [7, "E7", "Meetup", "In-person", 1, "Munich", 20260215, 80, N, "Community team", 0],
    [8, "E8", "Meetup", "In-person", 3, "London", 20260922, 60, N, "Community team", 1],  # upcoming: never counted
], columns=EVENT_COLS)


class Helpers(unittest.TestCase):
    def test_quarter_label_at_boundaries(self):
        for key, want in [(20250401, "Q2 2025"), (20250630, "Q2 2025"), (20250701, "Q3 2025"), (20251231, "Q4 2025"),
                          (20260101, "Q1 2026"), (20260331, "Q1 2026"), (20260930, "Q3 2026")]:
            self.assertEqual(bp.qlabel(key), want, key)

    def test_round_half_away_like_bigquery(self):
        self.assertEqual(float(bp.round_half_away(2.5, 0)), 3.0)
        self.assertEqual(float(bp.round_half_away(-2.5, 0)), -3.0)  # numpy/pandas would give -2.0
        self.assertEqual(float(bp.round_half_away(0.285, 2)), 0.29)  # 0.285 is 0.28499999... in binary
        self.assertEqual(str(float(bp.round_half_away(-1e-15, 2))), "0.0")  # never "-0.0" in a CSV

    def test_calendar_matches_the_real_date_table_shape(self):
        cal = bp.quarter_calendar(make_date())
        self.assertEqual(list(cal.index), QUARTERS)
        self.assertEqual(list(cal.days), [91, 92, 92, 90, 91, 92])
        self.assertEqual(list(cal.loaded_days), [91, 92, 92, 90, 91, 79])

    def test_calendar_rejects_a_wrong_quarter_label(self):
        d = make_date()
        d.loc[d.date_key == 20250715, "quarter_label"] = "Q2 2025"
        with self.assertRaises(ValueError):
            bp.quarter_calendar(d)


class MemberTables(unittest.TestCase):
    def test_members_at_quarter_end(self):
        got = bp.member_quarter_series(MEMBER, QUARTERS)
        # legacy = M1, M2 = 2. Joined: Q2 25 M3; Q4 25 M5, M6; Q3 26 M4.
        self.assertEqual(list(got.joined), [1, 0, 2, 0, 0, 1])
        self.assertEqual(list(got.members_end), [3, 3, 5, 5, 5, 6])

    def test_profile_changes(self):
        got = bp.profile_changes(MEMBER, QUARTERS)
        self.assertEqual(list(got.profile_changes), [0, 1, 0, 2, 0, 1])      # M1 | M5, M6 | M4
        self.assertEqual(list(got.level_changes), [0, 1, 0, 1, 0, 0])        # M1 | M6
        self.assertEqual(list(got.level_step_up_one), [0, 1, 0, 0, 0, 0])    # M1 only: M6 jumped by 2
        self.assertEqual(list(got.legacy_members), [0, 1, 0, 0, 0, 0])       # M1
        self.assertEqual(list(got.country_changes), [0] * 6)
        self.assertEqual(list(got.no_tracked_change), [0, 0, 0, 0, 0, 1])    # M4; M5 changed department

    def test_member_cube_uses_current_profile_and_join_quarter(self):
        got = bp.member_cube(MEMBER, COUNTRY, DEPT, QUARTERS)
        self.assertEqual(list(got.columns), ["country_code", "department_group", "level_key", "legacy"] + [q.lower().replace(" ", "_") for q in QUARTERS])
        want = pd.DataFrame([
            ["DE", "Services", 4, 0, 0, 0, 0, 0, 0, 1],      # M4, current profile level 4
            ["DE", "Technology", 2, 0, 1, 0, 0, 0, 0, 0],    # M3
            ["DE", "Technology", 3, 1, 0, 0, 0, 0, 0, 0],    # M1 at its second version (level 3)
            ["FR", "Services", 1, 1, 0, 0, 1, 0, 0, 0],      # M2 (legacy) + M5 (moved to Services, joined Q4 25)
            ["GB", "Services", 7, 0, 0, 0, 1, 0, 0, 0],      # M6 at level 7
        ], columns=got.columns)
        pd.testing.assert_frame_equal(got, want, check_dtype=False)
        self.assertEqual(int(got.drop(columns=["country_code", "department_group", "level_key"]).to_numpy().sum()), 6)


class EventTables(unittest.TestCase):
    def test_quarter_series(self):
        got = bp.event_quarter_series(EVENT, QUARTERS)
        self.assertEqual(list(got.events), [2, 1, 1, 1, 0, 0])               # a flagship event counts once, its sessions not at all
        self.assertEqual(list(got.seats), [600, 50, 500, 80, 0, 0])          # sessions carry the flagship seats; E8 is upcoming
        self.assertEqual(list(got.seats_inperson), [100, 50, 200, 80, 0, 0])
        self.assertEqual(list(got.seats_virtual), [500, 0, 0, 0, 0, 0])
        self.assertEqual(list(got.seats_hybrid), [0, 0, 300, 0, 0, 0])
        self.assertEqual(list(got.host_countries), [1, 1, 1, 1, 0, 0])       # the virtual webinar has no host country

    def test_portfolio(self):
        types, orgs = bp.event_portfolio(EVENT)
        self.assertEqual(types.to_dict("records"), [
            {"name": "Webinar", "events": 1, "seats": 500, "avg_seats": 500.0},
            {"name": "Flagship Session", "events": 2, "seats": 500, "avg_seats": 250.0},
            {"name": "Meetup", "events": 3, "seats": 230, "avg_seats": 76.7},   # the upcoming meetup is excluded
        ])
        self.assertEqual(orgs.to_dict("records"), [
            {"name": "Community team", "events": 3}, {"name": "Champions-led", "events": 1}, {"name": "Mentors-led", "events": 1}])

    def test_country_reach(self):
        got = bp.country_reach(MEMBER, EVENT, COUNTRY).set_index("country_code")
        # current members: DE 3 (M1, M3, M4), FR 2 (M2, M5), GB 1 (M6).
        # Top-level events with a host country: DE 3 (E1, the flagship event E4, E7), FR 1 (E3). Sessions are children, E2 is virtual, E8 is upcoming.
        self.assertEqual(got.members.to_dict(), {"DE": 3, "FR": 2, "GB": 1})
        self.assertEqual(got.events.to_dict(), {"DE": 3, "FR": 1, "GB": 0})
        self.assertEqual(got.member_share_pct.to_dict(), {"DE": 50.0, "FR": 33.33, "GB": 16.67})
        self.assertEqual(got.event_share_pct.to_dict(), {"DE": 75.0, "FR": 25.0, "GB": 0.0})
        self.assertEqual(got.gap_pp.to_dict(), {"DE": -25.0, "FR": 8.33, "GB": 16.67})
        self.assertEqual(list(got.index), ["GB", "FR", "DE"])  # biggest gap first

    def test_upcoming(self):
        got = bp.upcoming_events(EVENT, COUNTRY)
        self.assertEqual(got.to_dict("records"), [
            {"event_id": "E8", "event_type": "Meetup", "host_city": "London", "country_name": "United Kingdom", "start_date": "2026-09-22"}])


class EndToEnd(unittest.TestCase):
    def test_build_all_from_csv_files(self):
        with tempfile.TemporaryDirectory() as raw:
            for name, df in [("date", make_date()), ("member", MEMBER), ("event", EVENT), ("country", COUNTRY), ("department", DEPT)]:
                df.to_csv(os.path.join(raw, f"{name}.csv"), index=False)
            out = bp.build_all(raw)
        qs = out["quarter_series"]
        self.assertEqual(list(qs.columns), ["quarter_label", "loaded_days", "days", "joined", "members_end", "events", "seats",
                                            "seats_inperson", "seats_virtual", "seats_hybrid", "host_countries"])
        self.assertEqual(list(qs.members_end), [3, 3, 5, 5, 5, 6])
        self.assertEqual(list(qs.seats), [600, 50, 500, 80, 0, 0])
        self.assertEqual(list(qs.loaded_days), [91, 92, 92, 90, 91, 79])
        self.assertEqual(sorted(out), ["country_reach", "event_types", "member_cube", "organizers", "profile_changes", "quarter_series", "upcoming_events"])


if __name__ == "__main__":
    unittest.main()
