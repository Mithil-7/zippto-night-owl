import pathlib, re, pandas as pd, plotly.express as px, plotly.graph_objects as go, streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
HERE = pathlib.Path(__file__).parent

@st.cache_resource(show_spinner="Loading orders...")
def load():
    d = pd.read_parquet(HERE/"data/orders.parquet")
    d["night"] = d.hour_ist < 4
    d["hour_band"] = pd.cut(d.hour_ist, [0,4,11,16,21,24], right=False,
                            labels=["00-04 (night)","04-11","11-16","16-21","21-24"]).astype(str)
    d["margin"] = d.cm_before_store - d.store_alloc
    d["on_time"] = d.on_time.astype(float)
    for c in ["city", "store_id", "experiment_group", "customer_id"]:
        d[c] = d[c].astype("category")
    return d

d = load()

def summary(g, level):
    t = g.groupby(level, observed=True).agg(**{"Orders": ("gmv", "size"), "GMV": ("gmv", "sum"), "AOV": ("gmv", "mean"),
        "Margin per order": ("margin", "mean"), "On-time %": ("on_time", "mean")})
    n = g.groupby([level, "customer_id"], observed=True).size()
    t["Repeat rate %"] = 100*(n >= 2).groupby(level=0, observed=True).mean()
    t["On-time %"] *= 100
    return t.reset_index()

def answer(q):
    names = {"margin": "Margin per order", "aov": "AOV", "average order": "AOV", "on-time": "On-time %", "on time": "On-time %",
             "repeat": "Repeat rate %", "refund": "Refund rate %", "gmv": "GMV", "order": "Orders"}
    metric = next((v for k, v in names.items() if k in q), None)
    if metric is None:
        st.info("I couldn't find a metric in that. Try: orders, GMV, AOV, margin, on-time, repeat or refund."); return
    g, used = d, []
    cities = [c for c in d.city.unique() if c.lower() in q]
    if cities:
        g = g[g.city.isin(cities)]; used += cities
    if re.search(r"\bnight\b", q) and not re.search(r"\bday\b", q):
        g = g[g.night]; used.append("night")
    elif re.search(r"\bday\b", q) and not re.search(r"\bnight\b", q):
        g = g[~g.night]; used.append("day")
    for word, name in [("free", "free_delivery"), ("control", "control")]:
        if word in q and not ("free" in q and "control" in q):
            if word in q:
                g = g[g.experiment_group == name]; used.append(name)
    t = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", q)              # 11th -> 11
    t = re.sub(r"\b(\d+) week\b", r"week \1", t)                  # "11 week" -> "week 11"
    span = re.search(r"weeks? (\d+)\s*(?:to|-|and|until|till)\s*(?:week )?(\d+)", t)
    start = re.search(r"(?:from|since|after) (?:the )?week (\d+)|week (\d+) (?:onwards?|onward)", t)
    wk = re.search(r"week (\d+)", t)
    if span:
        lo, hi = int(span[1]), int(span[2])
        g = g[g.week.between(lo, hi)]; used.append(f"weeks {lo}-{hi}")
    elif start:
        lo = int(start[1] or start[2]) + (1 if "after" in start[0] else 0)
        g = g[g.week >= lo]; used.append(f"week {lo} onwards")
    elif wk:
        g = g[g.week == int(wk[1])]; used.append(f"week {wk[1]}")
    elif "launch" in q:
        g = g[g.week >= 9]; used.append("since launch")
    by = [col for key, col in [("city", "city"), ("week", "week"), ("hour", "hour_ist"), ("group", "experiment_group")]
          if re.search(rf"(by|per|each) {key}", q)]
    if re.search("night (vs|and|versus) day|day (vs|and|versus) night", q):
        by.append("night")
    if "free" in q and "control" in q:
        by.append("experiment_group")
    if g.empty:
        st.info("No orders match that."); return
    def value(x):
        if metric == "Refund rate %":
            return 100*x.refund_amount.sum()/x.gmv.sum()
        return metrics(x)[metric]
    st.caption("Filters used: " + (", ".join(used) or "none (all 16 weeks)"))
    if by:
        out = pd.DataFrame([{**dict(zip(by, k)), metric: value(x)} for k, x in g.groupby(by, observed=True)])
        st.dataframe(out.round(2), hide_index=True)
    else:
        st.metric(metric, f"{value(g):,.2f}")
st.title("Zippto Night Owl")
st.caption("Cleaned, delivered orders. Times in IST. Night = 00:00-04:00. Night delivery launched 28 Sep 2026 (week 9).")

st.error("**Decision: stop free night delivery.** Night orders lose ₹21.52 each after store cost, and the free-delivery "
         "lift in night orders fell from 36.6% (week 9) to 0.0% (week 16).")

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
    per_cust = g.customer_id.value_counts()
    per_cust = per_cust[per_cust > 0]
    return pd.Series({"Orders": len(g), "GMV": g.gmv.sum(), "AOV": g.gmv.mean(), "Margin per order": g.margin.mean(),
                      "Repeat rate %": 100*(per_cust >= 2).mean(), "On-time %": 100*g.on_time.mean()})

m = metrics(f)
for col, (k, v) in zip(st.columns(6), m.items()):
    text = f"{v:,.0f}" if k == "Orders" else f"₹{v/1e7:,.2f} Cr" if k == "GMV" else f"₹{v:,.2f}" if k in ("AOV","Margin per order") else f"{v:.2f}"
    col.metric(k, text)
st.caption("Margin = 22% of (GMV - discount) + delivery fee - rider - ₹7 packaging - night store cost. "
           "Repeat rate = customers in the current selection with 2+ orders. Refunds are not deducted from margin (per cost sheet).")

st.download_button("Download weekly summary (CSV)", lambda: summary(f, "week").to_csv(index=False),
                   "zippto_weekly_summary.csv", "text/csv")

t0, t1, t2, t3, t4, t5 = st.tabs(["Night vs day margin", "Weekly trend", "Drill-down", "Experiment", "Night forecast", "Ask the data"])
with t0:
    st.write("How one order's margin builds up, since launch. Uses the city picker below only.")
    ec = pd.read_csv(HERE.parent/"outputs/economics_by_city.csv")
    one = st.selectbox("City", ["All cities"] + sorted(ec.city.unique()), key="wf")
    for col, b in zip(st.columns(2), ["night", "day"]):
        r = ec[(ec.band == b) & ((ec.city == one) | (one == "All cities"))]
        a = lambda c: (r[c]*r.orders).sum()/r.orders.sum()
        steps = [a("net_revenue"), -a("rider"), -a("packaging"), -a("night_store")]
        fig = go.Figure(go.Waterfall(x=["Net revenue", "Rider", "Packaging", "Night store", "Margin"],
              y=steps + [0], measure=["relative"]*4 + ["total"],
              text=[f"₹{v:,.0f}" for v in steps + [a("cm_per_order")]], textposition="outside"))
        fig.update_layout(title=f"{b.title()} order", yaxis_range=[-70, 175])
        col.plotly_chart(fig, width="stretch")
    st.write("**What would change the result?** Contribution over 8 weeks, in ₹. The two-store column assumes 80% of orders are kept.")
    st.dataframe(pd.read_csv(HERE.parent/"outputs/scenarios.csv"), hide_index=True)

@st.fragment
def ask_tab():
    st.write("Ask about orders, GMV, AOV, margin, on-time, repeat rate or refund rate. Add a city, night or day, "
             "free or control, a week ('week 11', 'from week 11', 'weeks 9 to 12'), or 'by city / week / hour'. This is keyword matching, not a language model. "
             "It searches all 16 weeks unless you say 'since launch' or name a week, and ignores the sidebar.")
    ask = st.text_input("Question", "night margin by city since launch")
    if ask:
        answer(ask.lower())

with t5:
    ask_tab()

with t1:
    w = f.assign(band=f.night.map({True:"night", False:"day"})).groupby(["week","band"], observed=True).agg(
        Orders=("gmv","size"), GMV=("gmv","sum"), AOV=("gmv","mean"), **{"Margin per order":("margin","mean"),
        "On-time %":("on_time","mean")}).reset_index()
    w["On-time %"] *= 100
    pick = st.selectbox("Metric", ["Margin per order","Orders","GMV","AOV","On-time %"])
    st.plotly_chart(px.line(w, x="week", y=pick, color="band", markers=True), width="stretch")
@st.fragment
def drill():
    st.write("Drill from city to store to hour.")
    c = st.selectbox("City to open", ["All cities"] + sorted(f.city.unique()))
    level, g = "city", f
    if c != "All cities":
        g = f[f.city == c]
        s = st.selectbox("Store to open", ["All stores"] + sorted(g.store_id.unique()))
        level = "store_id"
        if s != "All stores":
            g, level = g[g.store_id == s], "hour_ist"
    table = summary(g, level)
    st.plotly_chart(px.bar(table, x=level, y="Margin per order"), width="stretch")
    st.dataframe(table.round(2), hide_index=True, width="stretch")
    with st.expander("Order rows (first 500)"):
        st.dataframe(g[["ts_ist","city","store_id","gmv","discount","refund_amount","margin","on_time","experiment_group"]].head(500), hide_index=True)

with t2:
    drill()

with t3:
    st.write("Night orders per assigned user by week (uses city filter only; always since launch).")
    base = d[d.city.isin(city)]
    # denominators: assigned users by city
    sizes = pd.read_csv(HERE/"data/group_sizes.csv")
    sizes = sizes[sizes.city.isin(city)].groupby("experiment_group").users.sum()
    e = base[base.night & (base.week >= 9)].groupby(["week","experiment_group"], observed=True).size().rename("orders").reset_index()
    e["experiment_group"] = e.experiment_group.astype(str)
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
