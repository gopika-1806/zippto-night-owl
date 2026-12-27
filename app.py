import duckdb, pandas as pd, streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    d = duckdb.sql("SELECT * FROM 'data/orders_clean.parquet'").df()
    band = lambda h: f"Night {h:02d}-{h+1:02d}" if h < 4 else "Day 04-12" if h < 12 else "Day 12-18" if h < 18 else "Day 18-24"
    d["hour_band"] = d.hr.map(band)
    d["week"] = pd.to_datetime(d.week).dt.strftime("%Y-%m-%d")
    return d

d = load()
st.title("Zippto Night Owl: do late-night orders make money?")
st.sidebar.header("Filters")
period = st.sidebar.radio("Period", ["Since launch (28 Sep)", "All 16 weeks"])
if period.startswith("Since"):
    d = d[d.since_launch]
for col, label in [("city", "City"), ("hour_band", "Hour band"), ("week", "Week starting"), ("grp", "Experiment group")]:
    pick = st.sidebar.multiselect(label, sorted(d[col].unique()), placeholder="All")
    if pick:
        d = d[d[col].isin(pick)]
if d.empty:
    st.warning("No orders match these filters.")
    st.stop()

def summary(x):
    per_cust = x.groupby("customer_id").size()
    return {"Orders": len(x), "GMV (Rs)": x.gmv.sum(), "AOV (Rs)": x.gmv.mean(), "Margin/order (Rs)": x.margin.mean(),
            "Repeat rate %": 100 * (per_cust >= 2).mean(), "On-time %": 100 * x.on_time.mean()}

for col, (k, v) in zip(st.columns(6), summary(d).items()):
    col.metric(k, f"{v:,.0f}" if k in ("Orders", "GMV (Rs)") else f"{v:,.1f}")
st.caption("Margin = 22% of (GMV - discount) + delivery fee - rider - Rs 7 packaging - night store cost "
           "(all night-enabled store-nights, spread over that store-week's night orders). Refunds are not deducted. "
           "Repeat rate = % of customers in the current selection with 2 or more orders.")

def table(by):
    return pd.DataFrame([{by: k, **summary(g)} for k, g in d.groupby(by)]).round(2)

t1, t2, t3, t4 = st.tabs(["Trends", "Drill-down", "Experiment", "Night vs day"])
with t1:
    w = table("week").set_index("week")
    metric = st.selectbox("Metric", list(w.columns), index=3)
    st.line_chart(w[metric])
    st.subheader("By city")
    st.dataframe(table("city"), hide_index=True)
    st.subheader("By hour band")
    st.dataframe(table("hour_band"), hide_index=True)
with t2:
    city = st.selectbox("1. City", sorted(d.city.unique()))
    d_all, d = d, d[d.city == city]
    st.dataframe(table("store_id"), hide_index=True)
    store = st.selectbox("2. Store", sorted(d.store_id.unique()))
    st.write("3. Orders (latest 500)")
    cols = ["order_id", "ts_ist", "customer_id", "grp", "gmv", "discount", "delivery_fee", "rider_cost", "store_cost", "margin", "on_time", "refund"]
    st.dataframe(d[d.store_id == store].sort_values("ts_ist", ascending=False)[cols].head(500), hide_index=True)
    d = d_all
with t3:
    st.write("Intention-to-treat, per assigned user, since launch. These tables ignore the sidebar filters.")
    st.dataframe(pd.read_csv("data/experiment_results.csv").round(4), hide_index=True)
    w = pd.read_csv("data/experiment_weekly.csv").set_index("week")
    st.subheader("Weekly lift in night orders per user (%), with 95% CI")
    st.line_chart(w[["lift_pct", "lo", "hi"]])
with t4:
    x = d.assign(part=d.is_night.map({True: "Night", False: "Day"}))
    st.dataframe(pd.DataFrame([{"part": k, **summary(g)} for k, g in x.groupby("part")]).round(2), hide_index=True)
    st.subheader("Night margin if every night order paid the Rs 25 fee (full period since launch)")
    st.dataframe(pd.read_csv("data/scenarios.csv"), hide_index=True)
