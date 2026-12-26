"""
Zippto Night Owl - Complete Analysis Script (Round 2)
Run this in the same folder as your CSV and JSON files:
  python zippto_analysis.py
It cleans the messy data, prints all 12 answers, and saves a clean CSV
for your dashboard (Looker Studio / Power BI / Streamlit).
"""

import json
import numpy as np
import pandas as pd

# =========================================================
# 1. LOAD ALL RAW FILES
# =========================================================
orders = pd.read_csv("orders.csv")
customers = pd.read_csv("customers.csv")
stores = pd.read_csv("stores.csv")
riders = pd.read_csv("riders.csv")
exp = pd.read_csv("experiment_assignment.csv")
rider_cost = pd.read_csv("cost_rider_by_hour.csv")
with open("cost_sheet.json", "r") as f:
    cost_sheet = json.load(f)

print(f"Loaded raw orders: {len(orders):,} rows")

# =========================================================
# 2. CLEAN THE MESSY DATA
# =========================================================

# Step 2a: Find raw rows stamped in UTC (ending with 'Z' or '+00:00') -> Q11
is_utc = orders["created_at"].str.endswith("Z") | orders["created_at"].str.contains(r"\+00:00$", regex=True)
q11_utc_rows = int(is_utc.sum())

# Step 2b: Convert all timestamps to India Standard Time (IST = UTC + 5h 30m)
ts_ist = pd.Series(index=orders.index, dtype="datetime64[ns]")
ts_ist[is_utc] = (
    pd.to_datetime(orders.loc[is_utc, "created_at"], utc=True)
    .dt.tz_convert("Asia/Kolkata")
    .dt.tz_localize(None)
)
ts_ist[~is_utc] = pd.to_datetime(orders.loc[~is_utc, "created_at"])
orders["created_at_ist"] = ts_ist

# Step 2c: Fix city spelling variations -> 4 clean city names
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
orders["city_clean"] = orders["city"].str.strip().str.lower().map(city_map)

# Step 2d: Remove duplicate order_ids (prefer 'app' over 'legacy_pos') -> Q10
orders["source_rank"] = orders["source_system"].map({"app": 0, "legacy_pos": 1}).fillna(2)
orders_sorted = orders.sort_values(["order_id", "source_rank", "created_at_ist"])
q10_dup_removed = int(orders_sorted.duplicated(subset=["order_id"], keep="first").sum())
clean_all = orders_sorted.drop_duplicates(subset=["order_id"], keep="first").copy()

# Step 2e: Remove internal test orders
clean_all = clean_all[~clean_all["is_test"]].copy()

# Step 2f: Add time flags (Night = 00:00 to 03:59 IST; Since launch = >= 28 Sep 2026)
launch_ts = pd.Timestamp("2026-09-28 00:00:00")
clean_all["hour_ist"] = clean_all["created_at_ist"].dt.hour
clean_all["is_night"] = clean_all["hour_ist"].between(0, 3)
clean_all["period"] = np.where(clean_all["is_night"], "night", "day")
clean_all["since_launch"] = clean_all["created_at_ist"] >= launch_ts
clean_all["base_order_id"] = clean_all["order_id"].str.replace(r"-R$", "", regex=True)

# Separate delivered orders and refund rows
delivered = clean_all[clean_all["status"] == "DELIVERED"].copy()
refunds = clean_all[clean_all["status"] == "REFUNDED"].copy()

# Link each refund back to its original order's city and night/day period
deliv_lookup = delivered.set_index("order_id")[["city_clean", "period"]]
refunds["base_city"] = refunds["base_order_id"].map(deliv_lookup["city_clean"]).fillna(refunds["city_clean"])
refunds["base_period"] = refunds["base_order_id"].map(deliv_lookup["period"]).fillna(refunds["period"])
refunds["since_launch"] = refunds["created_at_ist"] >= launch_ts

deliv_launch = delivered[delivered["since_launch"]].copy()
ref_launch = refunds[refunds["since_launch"]].copy()

# =========================================================
# 3. ANSWER ALL 12 BUSINESS QUESTIONS
# =========================================================

# Q1: Total cleaned delivered orders (all 16 weeks)
q1_delivered_all = len(delivered)

# Q2: Net GMV (GMV minus refunds) by city since launch, ranked
gmv_by_city = deliv_launch.groupby("city_clean")["gmv"].sum()
ref_by_city = ref_launch.groupby("base_city")["gmv"].sum()  # already negative
q2_net_gmv = gmv_by_city.add(ref_by_city, fill_value=0).sort_values(ascending=False)

# Q3: Night order share (%) since launch
q3_night_share = deliv_launch["is_night"].mean() * 100

# Q4: Average Order Value (GMV) for night vs day since launch
q4_aov = deliv_launch.groupby("period")["gmv"].mean()

# Q5: On-time % (delivered <= promised) for night vs day since launch
deliv_launch["on_time"] = deliv_launch["delivered_minutes"] <= deliv_launch["promised_minutes"]
q5_ontime = deliv_launch.groupby("period")["on_time"].mean() * 100

# Q6 & Q7: Contribution Margin per order (including zero-order store-nights)
rider_map = dict(zip(rider_cost["hour"], rider_cost["rider_cost_per_order"]))
deliv_launch["rider_cost"] = deliv_launch["hour_ist"].map(rider_map)
gm = cost_sheet["gross_margin_on_goods"]
pkg = cost_sheet["packaging_cost_per_order"]
store_night_cost = cost_sheet["night_store_cost_per_store_per_night_inr"]

deliv_launch["net_revenue"] = gm * (deliv_launch["gmv"] - deliv_launch["discount"]) + deliv_launch["delivery_fee"]
deliv_launch["cm_before_store"] = deliv_launch["net_revenue"] - deliv_launch["rider_cost"] - pkg

night_stores_df = stores[stores["night_enabled"]]
num_nights = (deliv_launch["created_at_ist"].max().normalize() - launch_ts.normalize()).days + 1
total_night_store_cost = len(night_stores_df) * num_nights * store_night_cost

night_df = deliv_launch[deliv_launch["is_night"]]
day_df = deliv_launch[~deliv_launch["is_night"]]

q6_night_cm = (night_df["cm_before_store"].sum() - total_night_store_cost) / len(night_df)
q6_day_cm = day_df["cm_before_store"].mean()

# Night CM per order by city (Q7)
city_night_cm = {}
for city, grp in night_df.groupby("city_clean"):
    c_stores = (night_stores_df["city"] == city).sum()
    c_cost = c_stores * num_nights * store_night_cost
    city_night_cm[city] = (grp["cm_before_store"].sum() - c_cost) / len(grp)
q7_city_night_cm = pd.Series(city_night_cm).sort_values()

# Q8: Night repeat rate (% of night customers with >= 2 night orders since launch)
night_cust_counts = night_df.groupby("customer_id")["order_id"].count()
q8_repeat_rate = (night_cust_counts >= 2).mean() * 100

# Q9: Refund rate (refunded GMV as % of delivered GMV) night vs day
q9_refund_rate = (
    ref_launch.groupby("base_period")["gmv"].sum().abs()
    / deliv_launch.groupby("period")["gmv"].sum()
) * 100

# Q12: Experiment (night orders per assigned user & % lift)
night_orders_per_cust = night_df.groupby("customer_id")["order_id"].count()
exp_df = exp.copy()
exp_df["night_orders"] = exp_df["customer_id"].map(night_orders_per_cust).fillna(0)
exp_summary = exp_df.groupby("experiment_group").agg(
    assigned_users=("customer_id", "count"),
    total_night_orders=("night_orders", "sum"),
    night_orders_per_user=("night_orders", "mean"),
)
free_rate = exp_summary.loc["free_delivery", "night_orders_per_user"]
ctrl_rate = exp_summary.loc["control", "night_orders_per_user"]
q12_lift = ((free_rate - ctrl_rate) / ctrl_rate) * 100

# =========================================================
# 4. PRINT FINAL ANSWERS
# =========================================================
print("\n=== ZIPPTO NIGHT OWL: 12 BUSINESS ANSWERS ===")
print(f"Q1  Delivered orders (all 16 wks): {q1_delivered_all:,}")
print(f"Q2  Net GMV by city since launch:\n{q2_net_gmv.round(2).to_string()}")
print(f"Q3  Night order share since launch: {q3_night_share:.2f}%")
print(f"Q4  AOV (GMV): Night = Rs {q4_aov['night']:.2f} | Day = Rs {q4_aov['day']:.2f}")
print(f"Q5  On-time %: Night = {q5_ontime['night']:.2f}% | Day = {q5_ontime['day']:.2f}%")
print(f"Q6  CM/order:  Night = Rs {q6_night_cm:.2f} | Day = Rs {q6_day_cm:.2f}")
print(f"Q7  Night CM/order by city (worst first):\n{q7_city_night_cm.round(2).to_string()}")
print(f"Q8  Night repeat rate (>=2 orders): {q8_repeat_rate:.2f}%")
print(f"Q9  Refund rate: Night = {q9_refund_rate['night']:.2f}% | Day = {q9_refund_rate['day']:.2f}%")
print(f"Q10 Duplicate order rows removed: {q10_dup_removed:,}")
print(f"Q11 Raw rows stamped in UTC: {q11_utc_rows:,}")
print(f"Q12 Experiment: Free = {free_rate:.4f} | Control = {ctrl_rate:.4f} | Lift = {q12_lift:.2f}%")

# Save cleaned launch orders for your dashboard (Looker Studio / Streamlit / Power BI)
deliv_launch.to_csv("zippto_clean_launch_orders.csv", index=False)
print("\nSaved zippto_clean_launch_orders.csv for your dashboard!")
