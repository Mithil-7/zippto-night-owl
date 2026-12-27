"""Independent pandas re-computation of the 12 answers (no shared SQL)."""
import json, pandas as pd, numpy as np
from common import raw_dir
d = raw_dir()
o = pd.read_csv(d/"orders.csv"); raw = len(o)
utc = o.created_at.str.endswith("Z")
o["ts"] = pd.to_datetime(o.created_at.str.replace("T"," ").str.rstrip("Z")) + pd.to_timedelta(np.where(utc,330,0), unit="min")
o["city"] = o.city.str.strip().str.lower().replace({"bombay":"mumbai","bangalore":"bengaluru","blr":"bengaluru","gurgaon":"gurugram","hyd":"hyderabad"})
u = o.drop_duplicates("order_id"); dup = raw-len(u); u = u[~u.is_test]
ref = u[u.status=="REFUNDED"]; ref = (-ref.set_index(ref.order_id.str[:-2]).gmv)
x = u[u.status=="DELIVERED"].copy(); x["ref"] = x.order_id.map(ref).fillna(0)
x["night"] = x.ts.dt.hour<4; p = x[x.ts>="2026-09-28"].copy()
rider = pd.read_csv(d/"cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
cs = json.load(open(d/"cost_sheet.json"))
p["cm"] = cs["gross_margin_on_goods"]*(p.gmv-p.discount)+p.delivery_fee-p.ts.dt.hour.map(rider)-cs["packaging_cost_per_order"]
s = pd.read_csv(d/"stores.csv"); s = s[s.night_enabled]
nights = (p.ts.max().normalize()-pd.Timestamp("2026-09-28")).days+1
cost = len(s)*nights*cs["night_store_cost_per_store_per_night_inr"]
n, dy = p[p.night], p[~p.night]
e = pd.read_csv(d/"experiment_assignment.csv"); per = n.customer_id.map(e.set_index("customer_id").experiment_group).value_counts()/e.experiment_group.value_counts()
city_cost = s.city.str.lower().value_counts()*nights*cs["night_store_cost_per_store_per_night_inr"]
k = n.groupby("customer_id").size()
got = {"Q1":len(x), "Q2":(p.groupby("city").gmv.sum()-p.groupby("city").ref.sum()).round(2).sort_values(ascending=False).to_dict(),
 "Q3":round(100*p.night.mean(),2), "Q4":(round(n.gmv.mean(),2), round(dy.gmv.mean(),2)),
 "Q5":tuple(round(100*(a.delivered_minutes<=a.promised_minutes).mean(),2) for a in (n,dy)),
 "Q6":(round((n.cm.sum()-cost)/len(n),2), round(dy.cm.mean(),2)),
 "Q7":((n.groupby("city").cm.sum()-city_cost)/n.groupby("city").size()).round(2).sort_values().to_dict(),
 "Q8":round(100*(k>=2).mean(),2), "Q9":tuple(round(100*a.ref.sum()/a.gmv.sum(),2) for a in (n,dy)),
 "Q10":dup, "Q11":int(utc.sum()), "Q12":(per.round(4).to_dict(), round(100*(per.free_delivery/per.control-1),2))}
for key,v in got.items(): print(key,v)
