# Late Delivery Analysis — Olist E-Commerce Dataset
### Delivery SLA Root-Cause Analysis & Intervention Simulator — PostgreSQL + Python + Streamlit

A structured diagnosis of why deliveries breach their estimated delivery
window on Olist's Brazilian marketplace, built as a full case-study
workflow — **clarify → hypothesize → segment → diagnose → prioritize →
simulate → recommend** — rather than a single-pass exploratory notebook.

📄 One-page memo: [`memo/delivery_sla_root_cause_memo.md`](memo/delivery_sla_root_cause_memo.md)
📊 Dashboard: `dashboard/Home.py` (3 pages — SLA Overview, Root-Cause, Intervention Simulator)

---

## The problem

**8.20% of delivered orders breach their estimated delivery window**
(7,792 of 95,081). The default assumption is that slow sellers are the
cause. The data says otherwise: **83.3% of the excess delay time on late
orders comes from carrier transit, not seller processing** — confirmed
not just by the split itself but by correlation (carrier transit time
moves with total delay at r=0.83; seller processing barely moves it at
r=0.09). An intervention aimed only at sellers would miss most of the
actual problem.

This project answers the fuller question an operations team actually
needs answered: why are deliveries late, which operational segments are
driving it, is the late-rate metric itself trustworthy, and which
intervention reduces late deliveries most efficiently for the effort it
takes?

---

## The data

The [Olist Brazilian E-Commerce Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
on Kaggle — ~100K orders across customers, sellers, products, reviews,
and geolocation tables, with four order-lifecycle timestamps per order
(`purchase`, `approved`, `delivered_carrier`, `delivered_customer`) and
an `estimated_delivery_date` SLA target.

---

## The approach

**Step 1 — Build one honest source of truth, with every exclusion
documented.**
[`sql/02_delivery_master.sql`](sql/02_delivery_master.sql) builds
`delivery_ops_master`, the single view every other query in this project
reads from — instead of every analysis re-deriving its own filtering
logic and silently disagreeing with the others. Every exclusion is a
documented decision, not a hidden one: only `delivered` orders (can't
compute a delay for one that hasn't arrived); December 2016 dropped
(a known 1-order data-collection gap, not a business signal); orders
missing any of the four core timestamps dropped (a few hundred,
platform-wide); ~1.4% of delivered orders with a negative processing or
transit time dropped as data-entry errors, not real operational values;
multi-seller orders attributed to the first seller on the order, flagged
via a `multi_seller` column, since the SLA clock runs at order grain
while `order_items` is line-item grain.

**Step 2 — Decompose the delay, don't just report it.**
[`sql/03_delay_decomposition_and_measurement_check.sql`](sql/03_delay_decomposition_and_measurement_check.sql)
splits every late order's timeline into seller processing (approval →
carrier handoff) and carrier transit (handoff → customer delivery),
compares each against its own on-time-order benchmark, and checks which
step actually correlates with total delay — not just which step is
larger on average, since a step can be long but stable (not a cause of
lateness) or short but highly variable (a real cause).

**Step 3 — Check whether the metric itself can be trusted.**
The same file's measurement check catches something a late-rate-only
dashboard would miss entirely: some states have *wide* estimated-delivery
windows, so genuinely slow deliveries still get counted as "on time."
Late rate alone would rank these states as healthy. They aren't.

**Step 4 — Prioritize by volume × severity, not a top-10 list.**
[`sql/04_seller_risk_matrix.sql`](sql/04_seller_risk_matrix.sql) splits
sellers into a volume × late-rate quadrant (median-split on both axes,
sellers with ≥30 orders only, so the late rate is based on enough volume
to trust) rather than just naming the worst individual sellers — a
seller with a 25% late rate on 40 orders matters far less to the business
than one with a 12% late rate on 4,000 orders.

**Step 5 — Simulate the fix before recommending it.**
[`sql/06_intervention_simulation.sql`](sql/06_intervention_simulation.sql)
models two credible interventions — not ten — each benchmarked against a
real percentile of this platform's own performance distribution, not an
arbitrary target, and reports exactly how many late orders each would
avoid platform-wide.

**Step 6 — Put it in front of a decision-maker two ways.**
A parameterized 3-page Streamlit dashboard (so a reader can move the
sliders themselves, not just trust one static scenario) and a one-page
memo written the way you'd actually hand it to an operations leader —
executive conclusion first, caveats explicit, not buried in an appendix.

---

## What the data actually showed

**Finding 1 — Carrier transit accounts for most of the excess delay,
confirmed by both magnitude and correlation.**
83.3% of excess delay time on late orders traces to carrier transit,
16.7% to seller processing (see
[`figures/delay-decomposition.png`](figures/delay-decomposition.png)).
Carrier transit time correlates with total delay at r=0.83; seller
processing at only r=0.09 — carrier transit isn't just the larger share,
it's also the step that actually moves with how late an order ends up.

**Finding 2 — Late rate is not a reliable health metric in every
region.**
AP and AM post some of the lowest late rates on the platform (4.5%,
4.2%) but among the slowest actual delivery times (27.2, 26.4 days —
vs. São Paulo's 8.8 days). See
[`figures/measurement-check.png`](figures/measurement-check.png). Their
estimated-delivery windows are wide enough that genuinely slow
deliveries still clear the SLA bar. A region scorecard built on late
rate alone would rank these states as healthy operations, which
understates the real delivery-speed problem there.

**Finding 3 — A small set of sellers carries a disproportionate share
of the problem, and order size is not the driver intuition suggests.**
Of 611 sellers with ≥30 orders, 162 sit in the "Critical" quadrant
(above-median volume *and* above-median late rate) — 36,103 orders,
3,930 of them late (see
[`figures/seller-risk-matrix.png`](figures/seller-risk-matrix.png)).
Order size runs opposite to the expected pattern: single-item
orders run more late (8.37%) than 4+-item orders (6.3%) — see
[`figures/order-size.png`](figures/order-size.png) — while seasonality
is a real effect: the Black Friday/Cyber Monday window runs 19.8% late vs. 7.7%
the rest of the year, and Q1 (12.6%) runs meaningfully hotter than Q2
(5.1%).

**Finding 4 — A late delivery is the strongest driver of a bad review
found in this analysis.**
A late order gets a bad review (≤2 stars) at 5.8x the rate of an
on-time one (52.97% vs. 9.18%). SLA breach connects directly to customer
satisfaction, not just internal operations reporting.

**Finding 5 — The lowest-effort intervention available does not address
the dominant cause, and is still the recommended starting point.**
Reassigning the worst-performing 10% of sellers' volume to a
25th-percentile benchmark is projected to avoid 771 late deliveries — a
9.9% relative reduction — using only the existing seller network, with
no carrier renegotiation required. Bringing above-median-late-rate states
down to the platform median avoids a similar 688 orders (8.8%
reduction) but requires carrier/route-level change, a materially harder
lever to pull. See `dashboard/pages/3_Intervention_Simulator.py` for the
interactive version of both.

---

## Recommendation

Prioritize seller reassignment (the 162 "Critical"-quadrant sellers)
first — it's the cheaper lever, executable within the existing seller
network, and projected to cut late orders by ~10%. Treat regional
carrier-route improvement as the harder, higher-upside follow-on once the
seller-side fix is underway — it targets the 83% of the problem
(carrier transit) that a seller-only fix structurally cannot reach.
Full memo, with the executive framing and caveats: [`memo/delivery_sla_root_cause_memo.md`](memo/delivery_sla_root_cause_memo.md).

---

## Repo structure

```
memo/
  delivery_sla_root_cause_memo.md   1-page case-interview-style memo:
                                    executive conclusion, root cause,
                                    measurement check, segmentation,
                                    customer impact, intervention
                                    simulation, recommendation, caveat.

sql/
  00_load.sql                       Raw Olist CSV load (\COPY).
  01_schema.sql                     Table definitions.
  02_delivery_master.sql            delivery_ops_master — the single
                                    source of truth every other query
                                    reads from. Every row-exclusion
                                    decision is documented in the file's
                                    own header comment.
  03_delay_decomposition_and_measurement_check.sql
                                    Seller vs. carrier delay split +
                                    correlation check; late-rate
                                    measurement-bias check by state.
  04_seller_risk_matrix.sql         Volume x late-rate seller quadrant.
  05_segmentation.sql               Order size, quarter, season, and the
                                    monthly trend feeding the dashboard's
                                    executive overview page.
  06_intervention_simulation.sql    Seller-reassignment and regional
                                    what-if scenarios.
  07_verify.sql                     Row-count / data-quality sanity
                                    checks (run after 00_load.sql).

data_export.py                     Runs sql/02-06 against Postgres,
                                    writes every CSV the dashboard reads
                                    to data/exports/.

data/
  raw/                              Where raw Kaggle CSVs go locally
                                    (not committed — see .gitignore).
                                    See data/raw/README.md for the exact
                                    expected filenames.
  exports/                          Pre-computed CSVs (committed) — the
                                    dashboard runs on these directly, no
                                    live database required to view it.

dashboard/
  Home.py                          Landing page + navigation.
  pages/
    1_SLA_Overview.py               KPIs + monthly SLA breach trend.
    2_Root_Cause.py                 Delay decomposition, measurement
                                    check, seller risk matrix, order
                                    size/seasonality segmentation.
    3_Intervention_Simulator.py     Parameterized what-if sliders for
                                    both intervention scenarios.

figures/                            Static PNG exports of each dashboard
                                    chart, for viewing without running
                                    Streamlit.

scripts/
  test_connection.py                Quick Postgres connectivity check
                                    (expects 99,441 total orders).

requirements.txt
```

---

## Running it

**Dashboard only (no database needed):** the CSVs in `data/exports/`
were generated directly from the raw Kaggle data and are already
committed, so the dashboard runs standalone:

```bash
pip install -r requirements.txt
streamlit run dashboard/Home.py
```

**Full pipeline (regenerate everything from a live Postgres DB):**

```bash
createdb olist
psql olist -f sql/01_schema.sql
psql olist -f sql/00_load.sql          # expects raw Olist CSVs in /data — edit paths for your setup, see data/raw/README.md
psql olist -f sql/02_delivery_master.sql
python data_export.py                  # re-writes data/exports/*.csv from the live DB
streamlit run dashboard/Home.py
```

`scripts/test_connection.py` is a quick sanity check the DB loaded
correctly before running the rest of the pipeline — it expects a count of
99,441 total orders.

---

## What this project deliberately keeps narrow

Two intervention scenarios, not ten. No invented "logistics partner" or
"carrier ID" field — the raw dataset doesn't have one, so the
seller→carrier→customer decomposition uses only the timestamps that
actually exist. The case-interview memo and the Streamlit dashboard are
the deliverable — there's no separate BI-tool file layered on top of the
same analysis.

---

## Data quality notes

Carried into `delivery_ops_master` and documented directly in
[`sql/02_delivery_master.sql`](sql/02_delivery_master.sql)'s header
comment, not just asserted here:

- December 2016 excluded — a known 1-order data-collection gap, not a
  business signal.
- Orders missing any of the four core timestamps are dropped (a few
  hundred, platform-wide).
- ~1.4% of delivered orders have a negative processing or transit time
  (data-entry errors) and are dropped rather than silently included.
- Multi-seller orders are attributed to the first seller on the order for
  SLA purposes — order items are line-item grain, the SLA clock runs at
  order grain.

---

## Limitations

Intervention simulations are observational, not causal — they estimate
what reassigning volume *would* avoid based on other sellers'/regions'
historical performance, not a guarantee any specific change hits that
benchmark. Cost-per-late-order and the operational cost of executing
either intervention aren't modeled; see the memo's caveat section before
treating this as a resourcing decision.

---

## Tech stack

**PostgreSQL** (7 SQL files, window functions, percentile-based
benchmarking) · **Python** (pandas, SQLAlchemy) · **Streamlit + Plotly**
(3-page interactive dashboard) · Data:
[Olist Brazilian E-Commerce Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
(Kaggle)

---
*Not an operations/logistics consulting deliverable — a portfolio
analysis project structured like one.*
