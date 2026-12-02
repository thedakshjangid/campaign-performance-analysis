import sys
from pathlib import Path

import numpy as np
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


def test_bootstrap_interval_contains_point_estimate(df):
    c = df[df.campaign_id == 1178]
    r = a.cost_per_purchase_bootstrap(c, "age", "30-34", "45-49", n_boot=500)
    assert r["ci95_low"] <= r["difference_b_minus_a"] <= r["ci95_high"]


def test_reallocation_keeps_total_budget(df):
    seg, s = a.reallocate(df)
    assert seg.new_spent.sum() == pytest.approx(seg.spent.sum())
    assert s["from_segments"] != s["to_segments"]


def test_reallocation_moves_money_to_cheaper_segments():
    seg, s = a.reallocate(tiny(), move_share=0.5)
    assert s["extra_purchases_estimate"] > 0
    assert s["cost_per_purchase_after_estimate"] < s["cost_per_purchase_before"]
