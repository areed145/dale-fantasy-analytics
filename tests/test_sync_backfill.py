import pandas as pd

from ffa import sync as sync_mod
from yahoo_fakes import collection, player


def team(tid, name, pts):
    return {"team": [[{"team_id": str(tid)}, {"name": name}], {"team_points": {"total": str(pts)},
                                                               "team_projected_points": {"total": "100"}}]}


class FakeClient:
    def __init__(self):
        self.roster_weeks = set()

    def league_key(self, season=None):
        return "461.l.887723"

    def league_meta(self, lk):
        return {"current_week": "3", "start_week": "1", "end_week": "17", "is_finished": "0"}

    def standings(self, lk):
        t = [[{"team_id": "8"}, {"name": "Us"}], {"team_standings": {"rank": "1", "outcome_totals": {"wins": "2", "losses": "0", "ties": "0"}, "points_for": "200"}}]
        return {"league": [{}, {"standings": [{"teams": collection([{"team": t}])}]}]}

    def scoreboard(self, lk, week):
        status = "postevent" if week < 3 else "midevent"
        mu = {"matchup": {"status": status, "0": {"teams": collection([team(8, "Us", 100 + week), team(3, "Them", 90)])}}}
        return {"league": [{}, {"scoreboard": {"0": {"matchups": collection([mu])}}}]}

    def roster_with_points(self, team_key, week):
        self.roster_weeks.add(week)
        return {"team": [[{}], {"roster": {"0": {"players": collection([player("Brock Purdy", "QB", "SF", slot="QB", points=20)])}}}]}


def test_backfill_all_weeks_skips_unfinished(tmp_path, monkeypatch):
    monkeypatch.setattr(sync_mod, "SYNC_DIR", tmp_path)
    fake = FakeClient()
    res = sync_mod.sync(None, client=fake)
    assert res["weeks"] == [1, 2]
    assert fake.roster_weeks == {1, 2}
    m = pd.read_csv(tmp_path / "matchups_2026.csv")
    assert sorted(m.week.unique()) == [1, 2, 3]  # scoreboards for every week, rosters only for final ones
    # re-running is idempotent (upsert, no duplicates)
    sync_mod.sync(None, client=FakeClient())
    assert len(pd.read_csv(tmp_path / "matchups_2026.csv")) == len(m)
