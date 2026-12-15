import pandas as pd
import pytest

from ffa import data
from ffa.analytics import team


@pytest.fixture
def starters():
    return data.starters(2026, 8)


def test_seed_has_14_weeks_of_9_starters(starters):
    assert starters.groupby("week").size().eq(9).all()
    assert starters.week.nunique() == 14


def test_weekly_totals_match_season_notes(starters):
    w = team.weekly_summary(starters).set_index("week")
    assert w.loc[1, "points"] == pytest.approx(133.96)
    assert w.loc[9, "points"] == pytest.approx(73.08)
    # Notes: weeks 1-13 average 108.3 against 110.6 projected
    first13 = w.loc[1:13]
    assert first13.points.mean() == pytest.approx(108.3, abs=0.05)
    assert first13.projected.mean() == pytest.approx(110.6, abs=0.05)


def test_player_trends_ignore_zero_projection(starters):
    t = team.player_trends(starters).set_index("player")
    gibbs = t.loc["Jahmyr Gibbs"]
    assert gibbs.starts == 12
    assert gibbs.avg_pts == pytest.approx(27.1, abs=0.05)
    assert gibbs.diff_per_start == pytest.approx(4.8, abs=0.05)
    # Etienne's week-3 0.00 projection is excluded from the projection columns
    et = t.loc["Travis Etienne Jr."]
    assert et.starts == 5 and et.rated == 4
    assert t.loc["Jayden Daniels"].beat_rate == 0


def test_te_is_weakest_slot(starters):
    assert team.slot_strength(starters).iloc[0].slot == "TE"


def test_consistency_flags_bust_weeks():
    weekly = pd.DataFrame({"week": [1, 2, 3, 4], "points": [130, 70, 120, 80], "projected": [110] * 4})
    c = team.consistency(weekly, boom=119, bust=81)
    assert c["boom_weeks"] == [1, 3] and c["bust_weeks"] == [2, 4]
