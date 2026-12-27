import pathlib, pandas as pd, plotly.express as px, streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
HERE = pathlib.Path(__file__).parent

@st.cache_data
def load():
    d = pd.read_parquet(HERE/"data/orders.parquet")
    d["night"] = d.hour_ist < 4
    d["hour_band"] = pd.cut(d.hour_ist, [0,4,11,16,21,24], right=False,
                            labels=["00-04 (night)","04-11","11-16","16-21","21-24"]).astype(str)
    d["margin"] = d.cm_before_store - d.store_alloc
    d["on_time"] = d.on_time.astype(float)
    return d

d = load()
st.title("Zippto Night Owl")
st.caption("Cleaned, delivered orders. Times in IST. Night = 00:00-04:00. Night delivery launched 28 Sep 2026 (week 9).")

sb = st.sidebar
city = sb.multiselect("City", sorted(d.city.unique()), default=sorted(d.city.unique()))
bands = ["00-04 (night)","04-11","11-16","16-21","21-24"]
band = sb.multiselect("Hour band (IST)", bands, default=bands)
weeks = sb.slider("Week", 1, 16, (9, 16))
grp = sb.radio("Experiment group", ["All","free_delivery","control"])
sb.caption("Groups were assigned at launch. Pick weeks 9-16 to read them as an experiment.")

f = d[d.city.isin(city) & d.hour_band.isin(band) & d.week.between(*weeks)]
if grp != "All":
    f = f[f.experiment_group == grp]
if f.empty:
    st.warning("No orders match these filters."); st.stop()

def metrics(g):
    per_cust = g.groupby("customer_id").size()
    return pd.Series({"Orders": len(g), "GMV": g.gmv.sum(), "AOV": g.gmv.mean(), "Margin per order": g.margin.mean(),
                      "Repeat rate %": 100*(per_cust >= 2).mean(), "On-time %": 100*g.on_time.mean()})

m = metrics(f)
for col, (k, v) in zip(st.columns(6), m.items()):
    text = f"{v:,.0f}" if k == "Orders" else f"₹{v/1e7:,.2f} Cr" if k == "GMV" else f"₹{v:,.2f}" if k in ("AOV","Margin per order") else f"{v:.2f}"
    col.metric(k, text)
st.caption("Margin = 22% of (GMV - discount) + delivery fee - rider - ₹7 packaging - night store cost. "
           "Repeat rate = customers in the current selection with 2+ orders. Refunds are not deducted from margin (per cost sheet).")

t1, t2, t3, t4 = st.tabs(["Weekly trend", "Drill-down", "Experiment", "Night forecast"])
with t1:
    w = f.assign(band=f.night.map({True:"night", False:"day"})).groupby(["week","band"]).agg(
        Orders=("gmv","size"), GMV=("gmv","sum"), AOV=("gmv","mean"), **{"Margin per order":("margin","mean"),
        "On-time %":("on_time","mean")}).reset_index()
    w["On-time %"] *= 100
    pick = st.selectbox("Metric", ["Margin per order","Orders","GMV","AOV","On-time %"])
    st.plotly_chart(px.line(w, x="week", y=pick, color="band", markers=True), width="stretch")
with t2:
    st.write("Drill from city to store to hour.")
    c = st.selectbox("City to open", ["All cities"] + sorted(f.city.unique()))
    level, g = "city", f
    if c != "All cities":
        g = f[f.city == c]
        s = st.selectbox("Store to open", ["All stores"] + sorted(g.store_id.unique()))
        level = "store_id"
        if s != "All stores":
            g, level = g[g.store_id == s], "hour_ist"
    table = g.groupby(level).apply(metrics, include_groups=False).reset_index()
    st.plotly_chart(px.bar(table, x=level, y="Margin per order"), width="stretch")
    st.dataframe(table.round(2), hide_index=True, width="stretch")
    with st.expander("Order rows (first 500)"):
        st.dataframe(g[["ts_ist","city","store_id","gmv","discount","refund_amount","margin","on_time","experiment_group"]].head(500), hide_index=True)
with t3:
    st.write("Night orders per assigned user by week (uses city filter only; always since launch).")
    base = d[d.city.isin(city)]
    # denominators: assigned users by city
    sizes = pd.read_csv(HERE/"data/group_sizes.csv")
    sizes = sizes[sizes.city.isin(city)].groupby("experiment_group").users.sum()
    e = base[base.night & (base.week >= 9)].groupby(["week","experiment_group"]).size().rename("orders").reset_index()
    e["per_user"] = e.orders / e.experiment_group.map(sizes)
    st.plotly_chart(px.line(e, x="week", y="per_user", color="experiment_group", markers=True), width="stretch")
    p = e.pivot(index="week", columns="experiment_group", values="per_user")
    p["lift %"] = 100*(p.free_delivery/p.control - 1)
    st.dataframe(p.round(4))
    st.write("All cities, with 95% confidence intervals:")
    st.dataframe(pd.read_csv(HERE/"data/experiment_results.csv"), hide_index=True)
with t4:
    fc = pd.read_csv(HERE/"data/forecast_daily.csv", parse_dates=["date"])
    st.plotly_chart(px.line(fc[fc.city.isin(city)], x="date", y="forecast", color="city"), width="stretch")
    st.caption("Weekday pattern x average level of the last 28 days, 23 Nov - 20 Dec 2026. No holiday or price effects.")
