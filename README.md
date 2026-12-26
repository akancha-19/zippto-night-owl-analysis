# Zippto Night Owl Analysis

Data cleaning, unit economics, and A/B experiment analysis for **Zippto Night Owl** (India AI Open — Round 2, Data Analyst).

## Overview
Zippto launched late-night grocery delivery (**00:00–03:59 IST**) across 4 cities starting **28 September 2026** (Week 9 of a 16-week dataset starting 3 August 2026). This project cleans the raw order logs, links refund rows to original orders, answers all 12 business questions, and exports a clean dataset for dashboarding.

## Data Cleaning Rules (`zippto_analysis.py`)
- **Timestamps:** Converted 102,224 UTC-stamped rows (`Z` / `+00:00`) to IST (`Asia/Kolkata`).
- **City normalization:** Standardized city spellings into `Bengaluru`, `Mumbai`, `Gurugram`, and `Hyderabad`.
- **Deduplication:** Removed 3,702 duplicate `order_id` rows (preferring `app` over `legacy_pos`).
- **Test filtering:** Excluded internal test orders (`is_test = True`).
- **Refund linkage:** Kept negative `REFUNDED` rows (`-R` suffix) and mapped them back to their base order's city and day/night bucket.
- **Store costs:** Applied `cost_sheet.json` and `cost_rider_by_hour.csv` with the 16 night-enabled stores from `stores.csv` (4 per city × 56 nights × ₹2,300 = ₹2,060,800).

## Key Findings (Since Launch)
- **Delivered orders (all 16 weeks):** 316,981
- **Night order share:** 16.89% (29,343 / 173,726)
- **Net GMV by city:** Bengaluru (₹32.12M), Mumbai (₹29.16M), Gurugram (₹17.01M), Hyderabad (₹16.81M)
- **AOV (GMV):** Night ₹475.08 vs. Day ₹575.30
- **On-time %:** Night 80.31% vs. Day 66.58%
- **Contribution margin / order:** Night **₹-21.52** vs. Day **₹97.17**
- **Worst night CM city:** Hyderabad (**₹-52.14**), followed by Gurugram (₹-50.65), Mumbai (₹-9.41), Bengaluru (₹-1.77)
- **Night repeat rate (≥ 2 orders):** 85.72%
- **Refund rate:** Night 2.72% vs. Day 1.83%
- **Free-delivery experiment:** 0.7467 vs. 0.6501 night orders/assigned user (**+14.85%** lift)

## How to Run
Place `zippto_analysis.py` inside the extracted dataset folder and run:

```bash
python zippto_analysis.py
