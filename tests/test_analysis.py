import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import analysis as a  # noqa: E402


@pytest.fixture(scope="module")
def df():
    return a.load_clean()


def tiny():
    return pd.DataFrame({
        "ad_id": [1, 2, 3, 4],
        "campaign_id": [1178] * 4,
        "campaign": ["Campaign C (1178)"] * 4,
        "age": ["30-34", "30-34", "45-49", "45-49"],
        "gender": ["M", "F", "M", "F"],
        "interest": [1, 2, 3, 4],
        "impressions": [1000, 1000, 1000, 1000],
        "clicks": [10, 20, 10, 20],
        "spent": [10.0, 20.0, 40.0, 80.0],
        "total_conversion": [2, 2, 2, 2],
        "approved_conversion": [2, 2, 1, 1],
    })


def test_raw_data_passes_quality_checks(df):
    assert len(df) == 1143
    assert a.check_quality(df) == []


def test_quality_check_catches_bad_rows():
    bad = tiny()
    bad.loc[0, "clicks"] = 5000
    bad.loc[1, "approved_conversion"] = 9
    problems = a.check_quality(bad)
    assert "more clicks than impressions" in problems
    assert "more purchases than enquiries" in problems


def test_sql_totals_match_pandas(df):
    o = a.run_sql(df)["overall"].iloc[0]
    assert o.impressions == df.impressions.sum()
    assert o.purchases == df.approved_conversion.sum()
    assert o.spent == pytest.approx(df.spent.sum(), abs=0.01)
    assert o.cost_per_purchase == pytest.approx(df.spent.sum() / df.approved_conversion.sum(), abs=0.01)


def test_campaign_spend_shares_add_to_100(df):
    by = a.run_sql(df)["by_campaign"]
    assert by.share_of_spend_pct.sum() == pytest.approx(100, abs=0.2)


def test_interest_query_respects_minimum_purchases(df):
    assert (a.run_sql(df)["by_interest"].purchases >= 10).all()


def test_ctr_test_on_known_numbers():
    r = a.ctr_test(tiny(), "gender", "F", "M")
    assert r["ctr_a_pct"] == pytest.approx(2.0)
    assert r["ctr_b_pct"] == pytest.approx(1.0)
    assert r["relative_lift_pct"] == pytest.approx(100.0)
    assert r["p_value"] < 0.05


def test_ctr_test_finds_no_gap_when_rates_are_equal():
    same = tiny().assign(clicks=10)
    r = a.ctr_test(same, "gender", "F", "M")
    assert r["z"] == 0
    assert r["p_value"] == pytest.approx(1.0)


def test_funnel_on_known_numbers():
    f = a.run_sql(tiny())["funnel_by_age"].set_index("age")
    assert f.loc["45-49", "clicks_per_enquiry"] == 7.5         # 30 clicks / 4 enquiries
    assert f.loc["45-49", "enquiry_to_purchase_pct"] == 50.0   # 2 purchases / 4 enquiries
    assert f.loc["45-49", "cost_per_purchase"] == 60.0         # 120 spent / 2 purchases


@pytest.mark.parametrize("name", ["funnel_by_age", "funnel_by_gender", "funnel_by_age_gender"])
def test_funnel_groups_add_up_to_the_total(df, name):
    t = a.run_sql(df)
    for step in ["impressions", "clicks", "enquiries", "purchases"]:
        assert t[name][step].sum() == t["overall"][step].iloc[0]


def test_no_purchase_ads_match_pandas(df):
    n = a.run_sql(df)["no_purchase_ads"].iloc[0]
    rows = df[(df.spent > 0) & (df.approved_conversion == 0)]
    assert n.ads == len(rows)
    assert n.ads_with_enquiry == (rows.total_conversion > 0).sum()
    assert n.ads_with_enquiry + n.ads_without_enquiry == n.ads


def test_powerbi_file_keeps_every_ad_and_total(df):
    out = a.export_for_powerbi(df)
    assert len(out) == len(df)
    assert out.enquiries.sum() == df.total_conversion.sum()
    assert out.purchases.sum() == df.approved_conversion.sum()


def test_reallocation_keeps_total_budget(df):
    seg, s = a.reallocate(df)
    assert seg.new_spent.sum() == pytest.approx(seg.spent.sum())
    assert s["from_segments"] != s["to_segments"]


def test_reallocation_moves_money_to_cheaper_segments():
    seg, s = a.reallocate(tiny(), move_share=0.5)
    assert s["extra_purchases_estimate"] > 0
    assert s["cost_per_purchase_after_estimate"] < s["cost_per_purchase_before"]
