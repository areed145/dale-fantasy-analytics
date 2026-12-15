import pandas as pd
import pytest

from ffa.analytics import league, playoffs


def matchups():
    # 4 teams, 2 weeks. Team 1 always scores most; team 4 is unlucky in week 1.
    wk = {1: [(1, 4, 120, 110), (2, 3, 90, 80)], 2: [(1, 2, 130, 100), (3, 4, 95, 105)]}
    names = {1: "A", 2: "B", 3: "C", 4: "D"}
    rows = []
    for w, games in wk.items():
        for a, b, pa, pb in games:
            rows.append(dict(week=w, team_id=a, team_name=names[a], points=pa, opp_team_id=b, opp_points=pb, final=True))
            rows.append(dict(week=w, team_id=b, team_name=names[b], points=pb, opp_team_id=a, opp_points=pa, final=True))
    return pd.DataFrame(rows)


def test_all_play_and_luck():
    ap = league.all_play(matchups()).set_index("team_name")
    assert ap.loc["A", "ap_pct"] == 1.0
    # D scored 2nd-best in week 1 but lost: unlucky
    assert ap.loc["D", "luck"] < 0
    assert ap.luck.sum() == pytest.approx(0)


def test_power_rankings_top():
    assert league.power_rankings(matchups(), recent_weeks=1).iloc[0].team_name == "A"


def test_win_prob_symmetry():
    a, b = playoffs.TeamModel(1, "A", 110, 20), playoffs.TeamModel(2, "B", 100, 20)
    p = playoffs.win_prob(a, b)
    assert 0.5 < p < 1 and p + playoffs.win_prob(b, a) == pytest.approx(1)


def test_bracket_probabilities_sum_to_one():
    models = {i: playoffs.TeamModel(i, str(i), 100 + i, 20) for i in range(1, 7)}
    odds = playoffs.simulate_bracket([1, 2, 3, 4, 5, 6], models, sims=5000)
    assert odds.champion.sum() == pytest.approx(1, abs=0.01)
    assert odds.final.sum() == pytest.approx(2, abs=0.01)
    assert (odds.loc[odds.seed <= 2, "semifinal"] == 1).all()
