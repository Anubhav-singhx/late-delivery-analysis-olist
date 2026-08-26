# Olist Delivery SLA — Root-Cause & Intervention Recommendation

**To:** Operations Leadership &nbsp;|&nbsp; **From:** Analytics &nbsp;|&nbsp; **Re:** Why deliveries breach SLA and what to do about it

---

### Executive Conclusion

**8.20% of delivered orders breach their estimated delivery window** (7,792 of 95,081). This is not primarily a seller-dispatch problem: **83% of the excess delay time on late orders comes from carrier transit**, not seller processing. The highest-leverage, lowest-difficulty fix is reassigning volume away from the worst-performing 10% of sellers, which is projected to cut total late orders by ~10%.

### Root Cause

Decomposing each order's timeline into *seller processing* (approval → carrier handoff) and *carrier transit* (handoff → customer delivery), and comparing late orders against on-time-order benchmarks for each step:

| Component | Share of excess delay |
|---|---|
| Seller processing | 16.7% |
| **Carrier transit** | **83.3%** |

Correlation with total delay confirms it: carrier transit time moves with delay_days (r = 0.83); seller processing barely does (r = 0.09). **Interventions aimed only at seller behavior will miss most of the problem.**

### Measurement Check

Late rate alone is a misleading health metric in some regions. **AP and AM have among the lowest late rates on the platform (4.5%, 4.2%) but among the slowest actual delivery times** (27.2, 26.4 days — vs. São Paulo's 8.8 days). Their estimated-delivery windows are wide enough that genuinely slow deliveries still count as "on time." A region-level SLA scorecard built on late rate alone would rank these states as healthy; they are not.

### Segmentation

- **Seller:** 162 sellers (of 611 with ≥30 orders) sit in the "Critical" quadrant — above-median order volume **and** above-median late rate — accounting for 36,103 orders, 3,930 of them late.
- **Order size:** little effect (single-item orders run 8.4% late vs. 6.3% for 4+ items — not the driver intuition would suggest).
- **Season:** real effect. The Black Friday/Cyber Monday window runs a **19.8% late rate vs. 7.7%** the rest of the year (2.6x); Q1 (12.6%) runs hotter than Q2 (5.1%).

### Customer Impact

A late order is associated with a **5.8x higher rate of a bad review** (score ≤2): 53.0% of late orders get a bad review vs. 9.2% of on-time orders. SLA breach is not just an ops metric — it's the single strongest driver of review score found in this analysis.

### Intervention Simulation

| Intervention | Late orders avoided | Relative reduction | Operational difficulty |
|---|---|---|---|
| **A. Reassign worst 10% of sellers' volume** to a 25th-percentile benchmark late rate | 771 | 9.9% | Medium — reroute within existing seller network |
| B. Bring above-median-late-rate states down to the platform median | 688 | 8.8% | High — requires carrier/route-level change |

Both interventions are similar in scale; **A is materially cheaper to execute**, since it works entirely within the existing seller network rather than requiring carrier or logistics-route renegotiation.

### Recommendation

Prioritize **seller reassignment (Intervention A)** first: identify the 162 "Critical"-quadrant sellers (dashboard, page 2), begin routing new volume to benchmark-performing sellers in the same category/region, and re-measure in one quarter. Treat regional carrier-route improvement as the harder, higher-upside follow-on once the seller-side fix is in place — it's aimed at the 83% of the problem (carrier transit) that seller-level fixes can't reach on their own.

### Caveat

This is an observational simulation, not an A/B test — it estimates what reassigning volume *would* avoid based on other sellers' historical performance, not a causal guarantee that any specific seller swap achieves that benchmark rate. Cost-per-late-order and the operational cost of reassignment itself are not modeled here and should be added before this becomes a resourcing decision.

---
*Full analysis: `sql/` (02–06) · Dashboard: `dashboard/Home.py` · Data: Olist Brazilian E-Commerce Dataset (Kaggle), delivered orders, excluding the December 2016 data-collection gap.*
