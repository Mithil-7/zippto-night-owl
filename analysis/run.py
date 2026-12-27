"""Rebuilds every number: python analysis/run.py"""
import json, numpy as np, pandas as pd
from scipy import stats
from common import ROOT, connect, answer_queries

OUT = ROOT / "outputs"; OUT.mkdir(exist_ok=True)
con = connect(); q = lambda s: con.execute(s).df()
def save(df, name): df.to_csv(OUT / f"{name}.csv", index=False); print(f"\n## {name}\n{df.to_string(index=False)}")

# 12 answers
md = ["# The 12 answers", "", "Run `sql/01_clean.sql` first (`analysis/run.py` does it).", ""]
for qid, title, sql in answer_queries():
    res = q(sql); print(qid, res.to_dict("records"))
    md += [f"## {qid}. {title}", "", "| " + " | ".join(res.columns) + " |", "|" + "---|"*len(res.columns)]
    md += ["| " + " | ".join(str(v) for v in r) + " |" for r in res.itertuples(index=False)]
    md += ["", "```sql", sql, "```", ""]
(ROOT / "answers.md").write_text("\n".join(md), encoding="utf-8")

# data quality
n = lambda s: int(con.execute(s).fetchone()[0])
save(pd.DataFrame([
 ("Raw rows", "-", n("select count(*) from raw_orders")),
 ("UTC timestamps (legacy_pos, suffix Z)", "+5:30 to IST", n("select count(*) from raw_orders where created_at like '%Z'")),
 ("Non-standard city spellings", "mapped to 4 names", n("select count(*) from raw_orders where city not in ('Mumbai','Bengaluru','Gurugram','Hyderabad')")),
 ("Duplicate rows (same order_id)", "kept one", n("select (select count(*) from raw_orders)-(select count(*) from dedup_orders)")),
 ("  of which cross-system (app + legacy_pos)", "", n("select count(*) from (select order_id from std_orders group by 1 having count(distinct source_system)>1)")),
 ("Test orders (after de-duplication)", "removed", n("select (select count(*) from dedup_orders)-(select count(*) from valid_rows)")),
 ("Rows after de-duplication and tests", "-", n("select count(*) from valid_rows")),
 ("Refund rows (negative, '-R' id)", "linked to the original order", n("select count(*) from valid_rows where status='REFUNDED'")),
 ("Cancelled orders", "excluded from metrics", n("select count(*) from valid_rows where status='CANCELLED'")),
 ("Delivered orders (analysis table)", "-", n("select count(*) from orders_clean")),
], columns=["issue_or_step", "fix", "rows"]), "data_quality")

# unit economics: city x hour band, night store cost spread over each store-night's orders
con.execute("""CREATE TABLE cm AS SELECT o.*, CASE WHEN is_night THEN s.store_cost/s.orders ELSE 0 END AS store_alloc
 FROM orders_clean o LEFT JOIN store_nights s ON o.is_night AND o.store_id=s.store_id AND CAST(o.ts_ist AS DATE)=s.night""")
band = """CASE WHEN hour_ist<4 THEN printf('%02d-%02d (night)',hour_ist,hour_ist+1) WHEN hour_ist<11 THEN '04-11'
 WHEN hour_ist<16 THEN '11-16' WHEN hour_ist<21 THEN '16-21' ELSE '21-24' END"""
cols = """count(*) orders, round(avg(gmv),1) gmv, round(avg(discount),1) discount, round(avg(net_revenue),1) net_revenue,
 round(avg(rider_cost),1) rider, 7.0 packaging, round(avg(store_alloc),1) night_store, round(avg(cm_before_store-store_alloc),2) cm_per_order"""
save(q(f"select {band} hour_band, {cols} from cm where since_launch group by 1 order by 1"), "economics_by_hour")
save(q(f"select city, case when is_night then 'night' else 'day' end band, {cols} from cm where since_launch group by 1,2 order by 2 desc,1"), "economics_by_city")
save(q(f"select city, {band} hour_band, {cols} from cm where since_launch group by 1,2 order by 1,2"), "economics_city_hour")
save(q("""select case when is_night then 'night' else 'day' end band,
 round(avg(cm_before_store-store_alloc),2) base_cost_sheet,
 round(avg(cm_before_store-store_alloc-0.22*refund_amount),2) refund_lost_margin,
 round(avg(cm_before_store-store_alloc-refund_amount),2) refund_full_cash from cm where since_launch group by 1 order by 1 desc"""), "refund_sensitivity")

# experiment: per assigned user
u = q("""
with p as (select customer_id, count(*) pre_orders, avg(gmv) pre_aov, avg((promo_code is not null)::int) pre_promo
           from orders_clean where not since_launch group by 1),
 s as (select customer_id, count(*) filter(where is_night) night_orders, count(*) filter(where not is_night) day_orders,
   avg(gmv) filter(where is_night) night_aov, coalesce(sum(cm_before_store) filter(where is_night),0) night_cm,
   sum(cm_before_store) total_cm from orders_clean where since_launch group by 1)
select a.customer_id, a.experiment_group grp, c.city, date_diff('day', c.signup_date, date '2026-09-28') tenure_days,
 coalesce(pre_orders,0) pre_orders, pre_aov, pre_promo, coalesce(night_orders,0) night_orders, coalesce(day_orders,0) day_orders,
 night_aov, coalesce(night_cm,0) night_cm, coalesce(total_cm,0) total_cm
from assignment a join customers c using(customer_id) left join p using(customer_id) left join s using(customer_id)
order by 1""")
u["converted"] = (u.night_orders > 0).astype(float)
u["total_orders"] = u.night_orders + u.day_orders
T, C = u[u.grp == "free_delivery"], u[u.grp == "control"]

def compare(col, label, cuped=False):
    d = u[["grp", col, "pre_orders"]].dropna(subset=[col]).copy()
    if cuped:
        theta = np.cov(d[col], d.pre_orders)[0, 1] / d.pre_orders.var()
        d[col] = d[col] - theta * (d.pre_orders - d.pre_orders.mean())
    a, b = d[d.grp == "free_delivery"][col], d[d.grp == "control"][col]
    diff = a.mean() - b.mean(); va, vb = a.var()/len(a), b.var()/len(b); se = np.sqrt(va + vb)
    lift = a.mean()/b.mean() - 1
    lse = np.sqrt(va/b.mean()**2 + a.mean()**2*vb/b.mean()**4)  # delta method
    return dict(metric=label, control=round(b.mean(), 4), free=round(a.mean(), 4), diff=round(diff, 4),
        ci_low=round(diff-1.96*se, 4), ci_high=round(diff+1.96*se, 4), lift_pct=round(100*lift, 2),
        lift_ci_low=round(100*(lift-1.96*lse), 2), lift_ci_high=round(100*(lift+1.96*lse), 2),
        p_value=float(f"{stats.ttest_ind(a, b, equal_var=False).pvalue:.3g}"))

M = [("converted", "Night conversion (share with 1+ night order)"), ("night_orders", "Night orders per assigned user"),
     ("night_aov", "Night AOV per converter (Rs)"), ("night_cm", "Night contribution per user, before store cost (Rs)"),
     ("day_orders", "Day orders per assigned user"), ("total_orders", "All orders per assigned user"),
     ("total_cm", "All-day contribution per user, before store cost (Rs)")]
res = [compare(c, l) for c, l in M]
res += [compare(c, l + " [CUPED]", True) for c, l in M if c in ("night_orders", "day_orders", "total_cm")]
conv = u[u.night_orders > 0].assign(f=lambda d: d.night_orders)
a, b = conv[conv.grp == "free_delivery"].f, conv[conv.grp == "control"].f
se = np.sqrt(a.var()/len(a)+b.var()/len(b))
res.append(dict(metric="Night orders per converter (not randomised subset)", control=round(b.mean(), 4), free=round(a.mean(), 4),
    diff=round(a.mean()-b.mean(), 4), ci_low=round(a.mean()-b.mean()-1.96*se, 4), ci_high=round(a.mean()-b.mean()+1.96*se, 4),
    lift_pct=round(100*(a.mean()/b.mean()-1), 2), p_value=float(f"{stats.ttest_ind(a, b, equal_var=False).pvalue:.3g}")))
save(pd.DataFrame(res), "experiment_results")

bal = []
srm = stats.chisquare([len(C), len(T)]).pvalue
bal.append(("Users (SRM test vs 50/50)", len(C), len(T), round(srm, 3)))
for col in ["pre_orders", "pre_aov", "pre_promo", "tenure_days"]:
    x, y = C[col].dropna(), T[col].dropna()
    bal.append((col, round(x.mean(), 4), round(y.mean(), 4), round(stats.ttest_ind(x, y, equal_var=False).pvalue, 3)))
p_city = stats.chi2_contingency(pd.crosstab(u.city, u.grp))[1]
for city in sorted(u.city.unique()):
    bal.append((f"share in {city} (joint chi-square)", round((C.city == city).mean(), 4), round((T.city == city).mean(), 4), round(p_city, 3)))
save(pd.DataFrame(bal, columns=["check", "control", "free_delivery", "p_value"]), "randomisation")

# novelty: weekly lift
w = q("select week, experiment_group grp, customer_id, count(*) k from orders_clean where is_night and since_launch group by 1,2,3")
sizes = u.grp.value_counts(); rows = []
for wk, g in w.groupby("week"):
    m, v = {}, {}
    for grp in ["control", "free_delivery"]:
        k = g[g.grp == grp].k.to_numpy(); N = sizes[grp]
        m[grp] = k.sum()/N; v[grp] = ((k**2).sum()/N - m[grp]**2)/N
    a, b = m["free_delivery"], m["control"]; lse = np.sqrt(v["free_delivery"]/b**2 + a**2*v["control"]/b**4)
    rows.append((int(wk), round(b, 4), round(a, 4), round(100*(a/b-1), 2), round(100*(a/b-1-1.96*lse), 2), round(100*(a/b-1+1.96*lse), 2)))
nov = pd.DataFrame(rows, columns=["week", "control", "free", "lift_pct", "ci_low", "ci_high"]); save(nov, "novelty_weekly")
# trend test clustered by user: per-user change (weeks 13-16 minus weeks 9-12)
half = w.assign(x=np.where(w.week >= 13, w.k, -w.k)).groupby("customer_id").x.sum()
u["half_change"] = u.customer_id.map(half).fillna(0)
early = w[w.week <= 12].groupby("grp").k.sum()/sizes; late = w[w.week >= 13].groupby("grp").k.sum()/sizes
t = stats.ttest_ind(u[u.grp == "free_delivery"].half_change, u[u.grp == "control"].half_change, equal_var=False)
save(pd.DataFrame([dict(lift_weeks_9_12=round(100*(early.free_delivery/early.control-1), 2),
    lift_weeks_13_16=round(100*(late.free_delivery/late.control-1), 2), p_value_change=round(t.pvalue, 3))]), "novelty_test")

# scenarios (8 weeks, all 42k users)
store = q("select city, sum(store_cost) cost, count(*) store_nights from store_nights group by 1 order by 1")
x = q("select city, experiment_group grp, count(*) n, sum(cm_before_store) cm from orders_clean where is_night and since_launch group by 1,2")
rows = []
for _, s in store.iterrows():
    k = x[x.city == s.city].set_index("grp")
    users = u[u.city == s.city].grp.value_counts()
    r = dict(city=s.city, actual_loss_or_profit=round(k.cm.sum()-s.cost))
    for grp, name in [("control", "all_pay_fee"), ("free_delivery", "all_free")]:
        scale = users.sum()/users[grp]; cm_o = k.cm[grp]/k.n[grp]; orders = k.n[grp]*scale
        r[name] = round(orders*cm_o-s.cost)
        if grp == "control":
            r["orders_per_store_night"] = round(orders/s.store_nights, 1)
            r["breakeven_orders_per_store_night"] = round(2300/cm_o, 1)
            r["two_stores_80pct_orders_kept"] = round(0.8*orders*cm_o-s.cost/2)
    rows.append(r)
save(pd.DataFrame(rows), "scenarios")

# bonus 1: do night users order more in the day? before vs after launch
u["night_user"] = np.where(u.night_orders > 0, "night user", "non-night user")
g = u.groupby("night_user").agg(users=("customer_id", "size"), day_pre=("pre_orders", "mean"), day_post=("day_orders", "mean")).reset_index()
g["change"] = g.day_post-g.day_pre
save(g.round(3), "night_user_day_behaviour")
u["delta"] = u.day_orders-u.pre_orders
t = stats.ttest_ind(u[u.night_orders > 0].delta, u[u.night_orders == 0].delta, equal_var=False)
save(pd.DataFrame([{"difference_in_differences": round(g.change.iloc[0]-g.change.iloc[1], 4), "p_value": float(f"{t.pvalue:.3g}")}]), "night_user_did")

# bonus 2: 4-week night demand forecast (weekday factor x recent level), backtested
daily = q("select cast(ts_ist as date) d, city, count(*) y from orders_clean where is_night and since_launch group by 1,2 order by 1,2")
daily["d"] = pd.to_datetime(daily.d)
def fc(train, dates):
    s = train.set_index("d").y
    f = s.groupby(s.index.dayofweek).mean()/s.mean()
    level = (s/f.reindex(s.index.dayofweek).to_numpy()).tail(28).mean()
    return level*f.reindex(dates.dayofweek).to_numpy()
out, errs = [], []
for city, g in daily.groupby("city"):
    test = g.tail(14); pred = fc(g.iloc[:-14], pd.DatetimeIndex(test.d))
    errs.append((city, round(100*np.abs(pred-test.y).sum()/test.y.sum(), 1)))
    fut = pd.date_range(g.d.max()+pd.Timedelta(days=1), periods=28)
    resid = np.std(g.y.to_numpy()-fc(g, pd.DatetimeIndex(g.d)), ddof=1)
    for d, p in zip(fut, fc(g, fut)):
        out.append((d.date(), city, round(p, 1), round(p-1.96*resid, 1), round(p+1.96*resid, 1)))
f = pd.DataFrame(out, columns=["date", "city", "forecast", "low", "high"]); f.to_csv(OUT/"forecast_daily.csv", index=False)
save(pd.DataFrame(errs, columns=["city", "backtest_wape_pct_last_14_days"]), "forecast_backtest")
f["week"] = pd.to_datetime(f.date).map(lambda d: (d-pd.Timestamp("2026-11-23")).days//7+1)
save(f.pivot_table(index="week", columns="city", values="forecast", aggfunc="sum").round().reset_index(), "forecast_weekly")

# dashboard extract (synthetic IDs, no raw files)
q("""select customer_id, city, ts_ist, week, hour_ist, experiment_group, gmv, discount, refund_amount,
 cm_before_store, store_alloc, on_time, store_id from cm order by ts_ist""").to_parquet(ROOT/"dashboard/data/orders.parquet", index=False, compression="zstd")

u.groupby(["city","grp"]).size().rename("users").reset_index().rename(columns={"grp":"experiment_group"}).to_csv(ROOT/"dashboard/data/group_sizes.csv", index=False)
for name in ["experiment_results","forecast_daily"]:
    pd.read_csv(OUT/f"{name}.csv").to_csv(ROOT/f"dashboard/data/{name}.csv", index=False)
