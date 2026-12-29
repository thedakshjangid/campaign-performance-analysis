"""Campaign performance analysis for a public Facebook ads dataset.

Run:  python src/analysis.py
Writes tables, figures, metrics.json and an HTML report into reports/,
and a clean CSV for Power BI into powerbi/.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "KAG_conversion_data.csv"
SQL = ROOT / "sql" / "kpis.sql"
OUT = ROOT / "reports"
FIG = OUT / "figures"
POWERBI = ROOT / "powerbi"

CAMPAIGN_NAMES = {916: "Campaign A (916)", 936: "Campaign B (936)", 1178: "Campaign C (1178)"}


# ---------------------------------------------------------------- loading
def load_clean(path: Path = RAW) -> pd.DataFrame:
    """Read the raw export, rename columns, and run basic data checks."""
    df = pd.read_csv(path)
    df = df.rename(
        columns={
            "xyz_campaign_id": "campaign_id",
            "Impressions": "impressions",
            "Clicks": "clicks",
            "Spent": "spent",
            "Total_Conversion": "total_conversion",
            "Approved_Conversion": "approved_conversion",
        }
    )
    df["campaign"] = df["campaign_id"].map(CAMPAIGN_NAMES)
    df["spent"] = df["spent"].round(2)
    problems = check_quality(df)
    if problems:
        raise ValueError("Data quality checks failed: " + "; ".join(problems))
    return df


def check_quality(df: pd.DataFrame) -> list[str]:
    """Return a list of problems; an empty list means the data is usable."""
    problems = []
    if df["ad_id"].duplicated().any():
        problems.append("duplicate ad_id")
    if df[["impressions", "clicks", "spent", "total_conversion", "approved_conversion"]].lt(0).any().any():
        problems.append("negative values")
    if (df["clicks"] > df["impressions"]).any():
        problems.append("more clicks than impressions")
    if (df["approved_conversion"] > df["total_conversion"]).any():
        problems.append("more purchases than enquiries")
    if df["campaign"].isna().any():
        problems.append("unknown campaign id")
    if df.isna().any().any():
        problems.append("missing values")
    return problems


def export_for_powerbi(df: pd.DataFrame) -> pd.DataFrame:
    """Keep the useful columns, with plain names. One row = one ad."""
    out = df.rename(columns={"total_conversion": "enquiries", "approved_conversion": "purchases"})
    return out[["ad_id", "campaign", "age", "gender", "interest",
                "impressions", "clicks", "enquiries", "purchases", "spent"]]


def run_sql(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Run every named query in sql/kpis.sql against the dataframe."""
    text = SQL.read_text()
    blocks = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)[1:]
    con = duckdb.connect()
    con.register("ads", df)
    results = {}
    for name, body in zip(blocks[0::2], blocks[1::2]):
        query = "\n".join(line for line in body.splitlines() if not line.strip().startswith("--"))
        results[name] = con.execute(query).df()
    con.close()
    return results


# ---------------------------------------------------------------- significance test
def ctr_test(df: pd.DataFrame, col: str, a: str, b: str) -> dict:
    """Two-proportion z-test on click-through rate between two groups.

    It asks: if both groups really had the same rate, how surprising is this gap?
    z = gap / standard error. A small p-value means chance alone is unlikely."""
    g = df.groupby(col)[["clicks", "impressions"]].sum()
    x1, n1 = g.loc[a, "clicks"], g.loc[a, "impressions"]
    x2, n2 = g.loc[b, "clicks"], g.loc[b, "impressions"]
    p1, p2 = x1 / n1, x2 / n2
    pooled = (x1 + x2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / se
    p_value = 2 * stats.norm.sf(abs(z))
    return {
        "group_a": a,
        "group_b": b,
        "ctr_a_pct": round(100 * p1, 4),
        "ctr_b_pct": round(100 * p2, 4),
        "relative_lift_pct": round(100 * (p1 - p2) / p2, 1),
        "z": round(float(z), 2),
        "p_value": float(p_value),
    }


# ---------------------------------------------------------------- budget
def reallocate(df: pd.DataFrame, campaign_id: int = 1178, move_share: float = 0.2) -> tuple[pd.DataFrame, dict]:
    """Move part of the spend from the two most expensive age-gender segments
    to the two cheapest, assuming each segment keeps its current cost per purchase.

    This linear assumption is optimistic (costs usually rise as spend grows),
    so the result is an upper-bound estimate to test, not a promise."""
    c = df[df["campaign_id"] == campaign_id]
    seg = c.groupby(["age", "gender"], as_index=False)[["spent", "approved_conversion"]].sum()
    seg["cost_per_purchase"] = seg["spent"] / seg["approved_conversion"]
    seg = seg.sort_values("cost_per_purchase").reset_index(drop=True)
    best, worst = seg.head(2).index, seg.tail(2).index

    moved = seg.loc[worst, "spent"].sum() * move_share
    seg["new_spent"] = seg["spent"]
    seg.loc[worst, "new_spent"] = seg.loc[worst, "spent"] * (1 - move_share)
    best_weights = seg.loc[best, "spent"] / seg.loc[best, "spent"].sum()
    seg.loc[best, "new_spent"] = seg.loc[best, "spent"] + moved * best_weights
    seg["new_purchases"] = seg["new_spent"] / seg["cost_per_purchase"]

    before = seg["approved_conversion"].sum()
    after = seg["new_purchases"].sum()
    summary = {
        "campaign": CAMPAIGN_NAMES[campaign_id],
        "budget_moved": round(float(moved), 2),
        "share_of_campaign_spend_moved_pct": round(100 * moved / seg["spent"].sum(), 1),
        "from_segments": [f"{r.age} {r.gender}" for r in seg.loc[worst].itertuples()],
        "to_segments": [f"{r.age} {r.gender}" for r in seg.loc[best].itertuples()],
        "purchases_before": int(before),
        "purchases_after_estimate": round(float(after), 1),
        "extra_purchases_estimate": round(float(after - before), 1),
        "lift_pct_estimate": round(float(100 * (after - before) / before), 1),
        "cost_per_purchase_before": round(float(seg["spent"].sum() / before), 2),
        "cost_per_purchase_after_estimate": round(float(seg["new_spent"].sum() / after), 2),
    }
    return seg, summary


# ---------------------------------------------------------------- charts
INK, MUTED, GRID = "#1f2328", "#59636e", "#d8dee4"
BLUE, ORANGE = "#2f6fd6", "#d9822b"


def _style(ax, title, ylabel):
    ax.set_title(title, loc="left", fontsize=12, color=INK, pad=10)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)
    ax.tick_params(colors=MUTED)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot_cost_by_segment(seg: pd.DataFrame, path: Path):
    ages = sorted(seg["age"].unique())
    w = 0.38
    fig, ax = plt.subplots(figsize=(7.5, 4))
    for i, (g, color, label) in enumerate([("M", BLUE, "Men"), ("F", ORANGE, "Women")]):
        vals = [seg[(seg.age == a) & (seg.gender == g)]["cost_per_purchase"].iloc[0] for a in ages]
        x = [n + (i - 0.5) * (w + 0.02) for n in range(len(ages))]
        bars = ax.bar(x, vals, w, color=color, label=label)
        ax.bar_label(bars, fmt="%.0f", fontsize=8, color=MUTED, padding=2)
    ax.set_xticks(range(len(ages)), ages)
    ax.set_xlabel("Age group", color=MUTED)
    _style(ax, "Campaign C: cost per purchase by audience", "Spend per purchase")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def plot_spend_vs_purchases(by_campaign: pd.DataFrame, path: Path):
    total_p = by_campaign["purchases"].sum()
    labels = by_campaign["campaign"].tolist()
    spend = by_campaign["share_of_spend_pct"]
    purch = 100 * by_campaign["purchases"] / total_p
    x = range(len(labels))
    w = 0.38
    fig, ax = plt.subplots(figsize=(7.5, 4))
    b1 = ax.bar([n - w / 2 - 0.01 for n in x], spend, w, color=MUTED, label="Share of spend")
    b2 = ax.bar([n + w / 2 + 0.01 for n in x], purch, w, color=BLUE, label="Share of purchases")
    ax.bar_label(b1, fmt="%.1f%%", fontsize=8, color=MUTED, padding=2)
    ax.bar_label(b2, fmt="%.1f%%", fontsize=8, color=MUTED, padding=2)
    ax.set_xticks(x, labels)
    _style(ax, "Where the money went vs where the purchases came from", "Percent of total")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def plot_ctr_by_age(df: pd.DataFrame, path: Path):
    g = df.groupby(["age", "gender"])[["clicks", "impressions"]].sum()
    g["ctr"] = 100 * g["clicks"] / g["impressions"]
    ages = sorted(df["age"].unique())
    fig, ax = plt.subplots(figsize=(7.5, 4))
    for gender, color, label in [("M", BLUE, "Men"), ("F", ORANGE, "Women")]:
        vals = [g.loc[(a, gender), "ctr"] for a in ages]
        ax.plot(ages, vals, color=color, linewidth=2, marker="o", markersize=7, label=label)
    _style(ax, "Click-through rate rises with age", "CTR (%)")
    ax.set_xlabel("Age group", color=MUTED)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def plot_funnel_by_age(by_age: pd.DataFrame, path: Path):
    """Two panels: the step that changes a lot with age, and the step that changes little."""
    fig, (left, right) = plt.subplots(1, 2, figsize=(9, 4))
    b1 = left.bar(by_age["age"], by_age["clicks_per_enquiry"], 0.6, color=BLUE)
    b2 = right.bar(by_age["age"], by_age["enquiry_to_purchase_pct"], 0.6, color=BLUE)
    left.bar_label(b1, fmt="%.1f", fontsize=9, color=MUTED, padding=2)
    right.bar_label(b2, fmt="%.1f%%", fontsize=9, color=MUTED, padding=2)
    _style(left, "Click to enquiry: big gap by age", "Clicks needed per enquiry")
    _style(right, "Enquiry to purchase: small gap by age", "Enquiries that become purchases (%)")
    for ax in (left, right):
        ax.set_xlabel("Age group", color=MUTED)
    left.set_ylim(0, 25)
    right.set_ylim(0, 40)
    fig.tight_layout(w_pad=3)
    fig.savefig(path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------- report
def write_report(t: dict, tests: dict, realloc: dict, seg: pd.DataFrame, path: Path):
    o = t["overall"].iloc[0]

    def table(frame: pd.DataFrame) -> str:
        f = frame.copy()
        for col in f.select_dtypes("number").columns:
            if (f[col].dropna() % 1 == 0).all():
                f[col] = f[col].astype("Int64")
        return f.to_html(
            index=False, border=0, classes="t",
            float_format=lambda v: f"{v:,.4f}" if abs(v) < 1 else f"{v:,.2f}",
        )

    ctr = tests["ctr_women_vs_men"]
    ages = t["funnel_by_age"].set_index("age")
    young, old = ages.loc["30-34"], ages.loc["45-49"]
    c_ages = t["funnel_by_age_campaign_c"].set_index("age")
    c_young, c_old = c_ages.loc["30-34"], c_ages.loc["45-49"]
    nop = t["no_purchase_ads"].iloc[0]
    html = f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Campaign Performance Report</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#1f2328;background:#fff;max-width:900px;margin:0 auto;padding:24px 16px;line-height:1.5}}
h1{{font-size:1.6rem;margin-bottom:4px}} h2{{font-size:1.15rem;margin-top:2rem}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:16px 0}}
.k{{border:1px solid #d8dee4;border-radius:8px;padding:10px 12px}} .k b{{display:block;font-size:1.3rem}}
.k span{{color:#59636e;font-size:.85rem}} img{{max-width:100%;height:auto}}
table.t{{border-collapse:collapse;font-size:.85rem;width:100%;overflow-x:auto;display:block;white-space:nowrap;margin:16px 0}}
table.t th,table.t td{{padding:6px 8px;border-bottom:1px solid #d8dee4;text-align:right}}
table.t th:first-child,table.t td:first-child{{text-align:left}} .note{{color:#59636e;font-size:.9rem}}
</style></head><body>
<h1>Facebook Ads Campaign Performance</h1>
<p class="note">Public dataset of {int(o.ads):,} ads from one advertiser's three campaigns. Spend is in the dataset's own currency units.</p>
<div class="kpis">
<div class="k"><b>{int(o.impressions):,}</b><span>Impressions</span></div>
<div class="k"><b>{o.ctr_pct:.3f}%</b><span>Click-through rate</span></div>
<div class="k"><b>{o.cpc:.2f}</b><span>Cost per click</span></div>
<div class="k"><b>{int(o.purchases):,}</b><span>Purchases</span></div>
<div class="k"><b>{o.cost_per_purchase:.2f}</b><span>Cost per purchase</span></div>
</div>
<h2>1. Funnel: where do people drop off?</h2>
<img src="figures/funnel_by_age.png" alt="Clicks per enquiry and enquiry-to-purchase rate by age group">
<p>Ages 30-34 needed {young.clicks_per_enquiry} clicks per enquiry; ages 45-49 needed {old.clicks_per_enquiry}.
After an enquiry the groups are close: {young.enquiry_to_purchase_pct}% vs {old.enquiry_to_purchase_pct}% became purchases.
So most of the gap is between the click and the enquiry. The same pattern shows inside Campaign C alone
({c_young.clicks_per_enquiry} vs {c_old.clicks_per_enquiry} clicks per enquiry).</p>
<p>The data does not say why. Things to test: is the audience right, does the ad message promise something else, is the landing page hard to use?</p>
{table(t["funnel_by_age"].drop(columns=["impressions", "spent"]))}
{table(t["funnel_by_gender"].drop(columns=["impressions", "spent"]))}
{table(t["funnel_by_age_gender"].drop(columns=["impressions", "spent"]))}
<h2>2. Click-through rate by audience</h2>
<img src="figures/ctr_by_age.png" alt="CTR by age and gender">
<p>Women clicked at {ctr['ctr_a_pct']:.4f}% vs men at {ctr['ctr_b_pct']:.4f}% ({ctr['relative_lift_pct']}% higher; two-proportion z-test p = {ctr['p_value']:.1e}).
But the audiences that click most are not the ones that buy cheapest, as the next chart shows.</p>
<h2>3. Cost per purchase by audience (Campaign C)</h2>
<img src="figures/cost_per_purchase_by_segment.png" alt="Cost per purchase by age and gender">
<h2>4. Ads with no purchase</h2>
<p>{int(nop.ads)} ads spent {nop.spent:,.2f} ({nop.share_of_spend_pct}% of spend) without a purchase. This is not all waste:
{int(nop.ads_with_enquiry)} of them brought at least one enquiry ({int(nop.enquiries)} enquiries in total).
Only {int(nop.ads_without_enquiry)} ads, with {nop.spent_without_enquiry:,.2f} of spend, brought neither.</p>
<h2>5. Spend vs results by campaign</h2>
<img src="figures/spend_vs_purchases.png" alt="Share of spend and share of purchases by campaign">
{table(t["by_campaign"].drop(columns=["impressions"]))}
<h2>6. Budget recommendation</h2>
<p>Move {realloc['share_of_campaign_spend_moved_pct']}% of Campaign C's spend ({realloc['budget_moved']:,.2f}) from {', '.join(realloc['from_segments'])}
to {', '.join(realloc['to_segments'])}. If each audience kept its current cost per purchase, that would add about
{realloc['extra_purchases_estimate']:.0f} purchases ({realloc['lift_pct_estimate']}%) for the same budget.
This is an upper-bound estimate: costs usually rise as an audience gets more budget, so it should be tested with a small split first.</p>
{table(seg[["age","gender","spent","approved_conversion","cost_per_purchase","new_spent","new_purchases"]])}
<h2>7. Top interests by cost per purchase (at least 10 purchases)</h2>
{table(t["by_interest"].head(10))}
<h2>Limitations</h2>
<ul class="note">
<li>No sale values and no dates, so nothing here is about profit or trends.</li>
<li>Some enquiries and purchases happen without a click, so clicks per enquiry is a guide, not an exact rate.</li>
<li>Campaigns differ in size and probably in goal, so comparing them is a pointer, not proof.</li>
<li>The z-test covers click-through rate only. Gaps in the funnel and in cost per purchase are described, not tested.</li>
<li>The budget estimate assumes cost per purchase stays the same, so it is an upper bound.</li>
</ul>
</body></html>"""
    path.write_text(html)


# ---------------------------------------------------------------- main
def main() -> dict:
    OUT.mkdir(exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    POWERBI.mkdir(exist_ok=True)
    df = load_clean()
    t = run_sql(df)
    for name, frame in t.items():
        frame.to_csv(OUT / f"{name}.csv", index=False)

    export_for_powerbi(df).to_csv(POWERBI / "ads_clean.csv", index=False)

    tests = {"ctr_women_vs_men": ctr_test(df, "gender", "F", "M")}
    seg, realloc = reallocate(df)
    seg.to_csv(OUT / "reallocation.csv", index=False)

    plot_funnel_by_age(t["funnel_by_age"], FIG / "funnel_by_age.png")
    plot_cost_by_segment(seg, FIG / "cost_per_purchase_by_segment.png")
    plot_spend_vs_purchases(t["by_campaign"], FIG / "spend_vs_purchases.png")
    plot_ctr_by_age(df, FIG / "ctr_by_age.png")
    write_report(t, tests, realloc, seg, OUT / "report.html")

    o = t["overall"].iloc[0]
    metrics = {
        "overall": {k: (v.item() if hasattr(v, "item") else v) for k, v in o.items()},
        "no_purchase_ads": {k: (v.item() if hasattr(v, "item") else v) for k, v in t["no_purchase_ads"].iloc[0].items()},
        "funnel_by_age": t["funnel_by_age"].to_dict("records"),
        "tests": tests,
        "reallocation": realloc,
    }
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2, default=float))
    return metrics


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, default=float))
