"""Builds report/report.pdf and report/cfo_memo.pdf from outputs/. Run after run.py."""
import pandas as pd, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, Spacer, Image, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from common import ROOT
O, R = ROOT/"outputs", ROOT/"report"
read = lambda n: pd.read_csv(O/f"{n}.csv")
F = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("DV", F+"DejaVuSans.ttf")); pdfmetrics.registerFont(TTFont("DVB", F+"DejaVuSans-Bold.ttf"))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB", italic="DV", boldItalic="DVB")
S = getSampleStyleSheet()
for n in ["Title","Heading2","Heading3"]: S[n].fontName = "DVB"
S["BodyText"].fontName = "DV"; S["BodyText"].fontSize = 9; S["BodyText"].leading = 12.5
H = lambda t: Paragraph(t, S["Heading2"])
P = lambda t: Paragraph(t, S["BodyText"])
def T(df, widths=None):
    cell = S["BodyText"].clone("c", fontSize=7.5, leading=9)
    data = [[Paragraph(f"<b>{c}</b>", cell) for c in df.columns]]
    data += [[Paragraph("-" if pd.isna(v) else f"{v:g}" if isinstance(v,float) else str(v), cell) for v in r] for r in df.astype(object).values]
    return Table(data, colWidths=widths, repeatRows=1, style=[("GRID",(0,0),(-1,-1),.3,colors.grey),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#e8eaf0")),("VALIGN",(0,0),(-1,-1),"TOP")])

nov = read("novelty_weekly")
fig, ax = plt.subplots(figsize=(7,2.6))
ax.errorbar(nov.week, nov.lift_pct, yerr=[nov.lift_pct-nov.ci_low, nov.ci_high-nov.lift_pct], marker="o", capsize=3)
ax.axhline(0, color="grey", lw=.8); ax.set_xlabel("week"); ax.set_ylabel("lift %"); ax.set_title("Free delivery: lift in night orders per user (95% CI)")
plt.tight_layout(); plt.savefig(R/"novelty.png", dpi=180); plt.close()
chart = lambda: Image(str(R/"novelty.png"), width=480, height=178)

# ---------- memo (1 page) ----------
memo = [Paragraph("CFO memo: Zippto night delivery", S["Title"]), P("Data: 3 Aug - 22 Nov 2026. Night = 00:00-04:00 IST."),
 H("Decision"),
 P("<b>Stop free night delivery now, and do not expand nights.</b> Keep nights in Bengaluru and Mumbai at the ₹25 fee. In Gurugram and Hyderabad, trial 2 night stores per city instead of 4 for 6 weeks, and close nights there if contribution stays negative."),
 H("Three pieces of evidence"),
 P("<b>1. Nights lose money.</b> Each night order makes ₹48.71 before the night store cost and <b>-₹21.52</b> after it (day: +₹97.17). The 8-week loss is about ₹6.3 lakh. Hyderabad (-₹52.14) and Gurugram (-₹50.65) get about 21 orders per store-night under all-pay pricing and need about 36-38 to break even."),
 P("<b>2. Free delivery did not build a habit.</b> It lifted night orders per user 14.85% over 8 weeks, but the lift fell from 36.6% in week 9 to 0.0% in week 16. It cut night contribution per user by 31% (-₹12.48, 95% CI -₹14.16 to -₹10.80) and all-day contribution per user by ₹7.47 (CI -₹13.77 to -₹1.16)."),
 P("<b>3. Night customers did not start ordering more by day.</b> Their day orders went from 3.454 to 3.439 per user (8 weeks before vs after); other customers went from 3.399 to 3.437. Free delivery moved day orders by +0.95% (CI -0.8% to +2.7%), which is not significant."),
 chart(),
 H("Risks and what could change the answer"),
 P("• An 85.72% night repeat rate supports Growth's view that night users come back. It has no comparison group, and weekly night orders in the control group stayed roughly flat."),
 P("• The ₹25-for-all estimate (-₹3.7 lakh per 8 weeks; Bengaluru +₹0.75 lakh, Mumbai about break-even) assumes everyone behaves like the control group."),
 P("• The 2-store trial assumes 80% of orders are kept. That is a guess; if true, both cities are still slightly negative. Delivery radius may make it worse."),
 P("• Eight weeks is short. Longer-run retention, reputation and competitor effects are not measured. Night availability itself was not randomised."),
 H("Next check"), P("After 6 weeks: orders per store-night, contribution by city, and retention of customers who lose free delivery.")]
SimpleDocTemplate(str(R/"cfo_memo.pdf"), pagesize=A4, leftMargin=45, rightMargin=45, topMargin=30, bottomMargin=30).build(memo)

# ---------- report ----------
ec = ["orders","gmv","discount","net_revenue","rider","packaging","night_store","cm_per_order"]
ans = pd.DataFrame([
 (1,"Delivered orders after cleaning","316,981"),
 (2,"Net GMV by city since launch","1. Bengaluru ₹32,123,771.74; 2. Mumbai ₹29,164,027.49; 3. Gurugram ₹17,017,372.66; 4. Hyderabad ₹16,815,852.52"),
 (3,"Night share of orders","16.89%"),(4,"AOV night / day","₹475.08 / ₹575.30"),(5,"On-time night / day","80.31% / 66.58%"),
 (6,"Contribution margin per order night / day","-₹21.52 / ₹97.17"),(7,"Most negative night city","Hyderabad (-₹52.14)"),
 (8,"Night repeat rate","85.72% (7,687 of 8,968)"),(9,"Refund rate night / day","2.72% / 1.81%"),(10,"Duplicate rows removed","3,702"),
 (11,"Raw rows in UTC","102,224"),(12,"Night orders per assigned user","Free 0.7467, control 0.6501, lift 14.85%")], columns=["Q","Question","Answer"])
s = [Paragraph("Zippto Night Owl: analysis report", S["Title"]),
 P("<b>Bottom line:</b> nights lose ₹21.52 per order after store cost, and the free-delivery lift had disappeared by week 16. Recommendation: stop free delivery, keep nights only where they can break even."),
 H("1. Data quality (M1)"), T(read("data_quality"), [220,190,70]), Spacer(1,5),
 P("Order of steps: convert UTC to IST, standardise cities, de-duplicate on order_id, drop test orders, link refunds, keep delivered. De-duplicating on exact identical rows would miss most copies, because copies differ in time zone or city spelling. Rows affected by UTC and city issues are counted on raw data, so they overlap with duplicates and tests."),
 H("2. The 12 questions (M3)"), T(ans, [25,165,320]), P("Queries are in answers.md and sql/02_answers.sql. All 12 were recomputed separately in pandas (analysis/check.py) and matched."),
 H("3. Unit economics (M2)"),
 P("Per order: 22% × (GMV - discount) + delivery fee - rider cost for that IST hour - ₹7 packaging - night store cost. Night store cost is ₹2,300 per night-enabled store per night (16 stores × 56 nights = 896 store-nights), spread over that store-night's orders. No store-night was empty."),
 P("<b>By hour band</b> (₹ per order)"), T(read("economics_by_hour")[["hour_band"]+ec]),
 Spacer(1,6), P("<b>By city</b>"), T(read("economics_by_city")[["city","band"]+ec]),
 P("City by hour band is in outputs/economics_city_hour.csv. Night is margin-negative in every city and hour; Bengaluru is closest to break-even."),
 Spacer(1,6), P("<b>Refunds.</b> The cost sheet's formula does not deduct them, so the headline does not. Sensitivity (₹ per order):"), T(read("refund_sensitivity")),
 Spacer(1,6), P("<b>On-time caveat.</b> Night orders promise 15 minutes and day orders 10. Against the same 15-minute bar, day is 96.8% and night 80.3%, so night delivery is not actually better."),
 H("4. Experiment readout (M4)"), P("<b>Randomisation</b>"), T(read("randomisation")),
 P("No sample-ratio mismatch; city mix, earlier order count, AOV and promo use are balanced. Signup tenure differs by about 3 days (p=0.009). That is small in size but is noted; adjusting for earlier order count (CUPED) does not change the conclusions."),
 Spacer(1,6), P("<b>Effects, weeks 9-16, per assigned user unless stated</b>"),
 T(read("experiment_results")[["metric","control","free","diff","ci_low","ci_high","lift_pct","p_value"]], [170,50,50,48,48,48,42,52]),
 P("Welch t-tests with normal 95% intervals. Night AOV and orders per converter are conditional on ordering, so they are descriptive. Several metrics were tested without multiple-comparison correction; all-day contribution (p=0.02) is the most fragile."),
 H("Novelty effect"), chart(), T(read("novelty_test").astype(object).assign(p_value_change="below 0.001")), T(nov),
 P("The lift shrank over time (change test p&lt;0.001), mainly because the free group ordered less at night. The 8-week average overstates the steady-state effect. The free-delivery group paid nothing at night and the control group ₹25; both paid ₹15 by day."),
 H("Could the experiment be wrong?"),
 P("Yes, in these ways. Both groups share stores and riders, so one group can affect the other. The test ran 8 weeks in 4 cities. Store cost is fixed and is excluded from per-user contribution. It tests free delivery, not whether night delivery should exist."),
 H("5. Scenarios (₹ contribution over 8 weeks)"), T(read("scenarios").rename(columns={"actual_loss_or_profit":"actual","orders_per_store_night":"orders / store-night","breakeven_orders_per_store_night":"break-even","two_stores_80pct_orders_kept":"2 stores"}), [75,65,65,70,70,65,65]),
 P("all_pay_fee and all_free scale one group up to all users. The two-store column is an assumption (80% of orders kept, half the store cost), not a measurement."),
 H("6. Bonus: day behaviour and forecast"), T(read("night_user_day_behaviour")), T(read("night_user_did")),
 P("No evidence that night users order more by day after launch. This is a before-and-after comparison of self-selected users, so it is not causal."),
 Spacer(1,6), P("<b>Night orders forecast, 4 weeks from 23 Nov</b> (weekday pattern × last 28 days' level; flat by week by design)"), T(read("forecast_weekly")), T(read("forecast_backtest")),
 H("7. Use of AI (M7)"), P("See AI_JUDGMENT.md in the repository.")]
SimpleDocTemplate(str(R/"report.pdf"), pagesize=A4, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40).build(s)
