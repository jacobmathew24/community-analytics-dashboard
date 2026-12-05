# Scope decisions

## The brief and what the data could support

The brief asked for an internal dashboard called **Analytical Data** with these rules:

> Every number must be reproducible from the tables. Do not invent categories or fill gaps with placeholder data.
> If a metric cannot be computed from the schema, leave it out and tell me.

It was written around a recruiting dataset: applications, open requisitions, offers, acceptance rate, time to hire,
headcount against plan, a hiring funnel, source effectiveness and onboarding readiness against a 95% target.
Dataset `P1` is a **community programme** dataset (members, events, countries, departments). After reading the schema
(`sql/00_data_profiling.sql`), none of the requested recruiting metrics could be computed, so none is shown.

| Requested | Computable from P1? | Why not |
|---|---|---|
| Applications, funnel stages, offers extended, offer acceptance rate | no | no table holds applications, stages or offers |
| Open requisitions, time to hire | no | no requisition, open date or hire date |
| Headcount against plan | no | no plan or target table; no headcount in the recruiting sense |
| Source effectiveness | no | `Channel` exists but **no table references it**, so there is nothing to count by channel |
| Onboarding readiness with a 95% target line | no | no onboarding data and no target value; a target line would be invented |
| Change against the prior quarter on every KPI | yes | done, with the partial-quarter rule below |
| Join facts to Department on `department_key` | yes | Member has `department_key`; Event has none, so events are not split by department |
| Exclude anything before 1 April 2025 | yes | applied everywhere; it is also where the Date table starts |

The dashboard therefore answers a question the data does support: **are events keeping pace with the growth of the membership,
and where?** The brief's design requirements were kept: a header KPI row with one large headline figure, filters as pills, change
callouts, frosted-glass panels on a soft light gradient, a single accent colour, tabular figures, chart titles that state the finding
with labelled axes, and a one-line takeaway under every view.

## Decisions

| Decision | Reason |
|---|---|
| Headline KPI is **event seats per 100 members** | It is the one figure that joins both fact sources (events and members) and answers the question above. Seats offered divided by members at quarter end |
| Headline period is **Q2 2026**, not Q3 2026 | Q3 2026 has 79 of 92 days. A partial quarter is never compared with a closed one |
| Year-ago comparison shown beside the quarterly change | Flagship events fall in Q2 2025, Q4 2025 and Q2 2026, so quarter-on-quarter alone is misleading for seats |
| Legacy members treated as already present | All 2,700 start on the first day of the window |
| No churn, retention or attrition | There is no exit date |
| Levels shown as raw keys 1 to 7 | There is no level lookup; inventing names would break the "no invented categories" rule |
| Segment and topic keys not used | No lookup tables |
| No attendance or fill rate | Only capacity (seats offered) exists |
| Channel and Contribution type left out | No fact table references them |
| Organiser read from `Event.organizer_type` | Same split as `Program` plus the Community team, which has no program key |
| Every chart has a Chart / Table toggle | Lets a reader check any bar against the number behind it |
| Hand-written SVG instead of a charting library | No JavaScript dependency to keep up to date, and full control over labels and tooltips. The only external request is the Inter font from Google Fonts, with a system-font fallback |
| One accent colour, plus a neutral grey for the comparison series; the partial quarter is the accent at lower opacity | At most two series per chart, each with a legend, and every chart has a table view, so colour is never the only way to read it |

## Not done, and why

- No forecasts, targets or statistical tests: nothing in the data defines a target and the series has six quarters.
- No individual-level view. `member_handle` is pseudonymous and the dashboard never shows it; only aggregates are published in `data/processed`.
