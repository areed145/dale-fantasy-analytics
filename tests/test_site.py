import json

import pytest

from ffa import site


def test_live_week_card(tmp_path, monkeypatch):
    live = {"week": 15, "round": "Playoff quarterfinal", "as_of": "Dec 18", "record": "8-6", "seed": 4,
            "opp_team_id": 2, "my_points": 35.38, "my_proj": 102.61, "opp_proj": 111.15,
            "moves": ["Added Tommy Tremble (TE, CAR), dropped Isiah Pacheco"]}
    lp = tmp_path / "live_week.json"
    lp.write_text(json.dumps(live))
    monkeypatch.setattr(site, "LIVE_PATH", lp)
    site.build(tmp_path / "out")
    html = (tmp_path / "out" / "index.html").read_text()
    assert "Week 15 · Playoff quarterfinal" in html
    assert "35.38 now · 102.61 projected" in html
    assert "111.15 projected" in html
    assert "8.5 behind on projections" in html
    assert "Tommy Tremble" in html
    assert ">8-6<" in html


def test_without_live_week(tmp_path, monkeypatch):
    monkeypatch.setattr(site, "LIVE_PATH", tmp_path / "missing.json")
    site.build(tmp_path / "out")
    html = (tmp_path / "out" / "index.html").read_text()
    assert "expected" in html and "now ·" not in html


@pytest.mark.parametrize("missing_projection", ["my_proj", "opp_proj"])
def test_given_missing_projection_when_building_live_card_then_omits_gap(tmp_path, monkeypatch, missing_projection):
    live = {"week": 15, "round": "Playoff quarterfinal", "as_of": "Dec 18", "record": "8-6", "seed": 4,
            "opp_team_id": 2, "my_points": 35.38, "my_proj": 102.61, "opp_proj": 111.15}
    live[missing_projection] = None
    lp = tmp_path / "live_week.json"
    lp.write_text(json.dumps(live))
    monkeypatch.setattr(site, "LIVE_PATH", lp)

    site.build(tmp_path / "out")

    html = (tmp_path / "out" / "index.html").read_text()
    assert "Yahoo has us" not in html


def test_semifinal_headline(tmp_path, monkeypatch):
    live = {"week": 16, "round": "Playoff semifinal", "as_of": "Dec 23", "seed": 4, "opp_team_id": 5, "opp_seed": 1,
            "my_proj": 112.79, "opp_proj": 111.99}
    lp = tmp_path / "live_week.json"
    lp.write_text(json.dumps(live))
    monkeypatch.setattr(site, "LIVE_PATH", lp)
    site.build(tmp_path / "out")
    html = (tmp_path / "out" / "index.html").read_text()
    assert "in the final" in html and "1 seed" in html and "0.8 ahead on projections" in html


def test_third_place_game_and_title_result(tmp_path, monkeypatch):
    live = {"week": 17, "round": "Third-place game", "as_of": "Jan 1", "seed": 4, "opp_team_id": 10, "opp_seed": 2,
            "my_proj": 122.6, "opp_proj": 118.0, "title_result": "Out: lost the semifinal"}
    lp = tmp_path / "live_week.json"
    lp.write_text(json.dumps(live))
    monkeypatch.setattr(site, "LIVE_PATH", lp)
    site.build(tmp_path / "out")
    html = (tmp_path / "out" / "index.html").read_text()
    assert "Win this one for third place" in html
    assert ">Out<" in html and "Lost the semifinal" in html
