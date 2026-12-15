import pandas as pd

from ffa import waivers
from yahoo_fakes import collection, player

AVAILABLE = {
    ("W", "TE"): [player("Harold Fannin Jr.", "TE", "Cle", pct=40, delta=12)],
    ("FA", "TE"): [player("Pat Freiermuth", "TE", "Pit", pct=30, delta=1),
                   player("Third TE", "TE", "Nyg", pct=5, delta=0)],
    ("FA", "DEF"): [player("Steelers", "DEF", "Pit", pct=20, delta=25)],
}
ROSTER = [
    player("Brock Purdy", "QB", "SF", slot="QB"),
    player("Jahmyr Gibbs", "RB", "Det", status="O", slot="BN"),
    player("Ashton Jeanty", "RB", "LV", slot="RB"),
    player("Jordan Mason", "RB", "Min", slot="RB"),
    player("Isiah Pacheco", "RB", "Det", slot="BN"),
    player("Carnell Tate", "WR", "Ten", slot="WR"),
    player("Drake London", "WR", "Atl", slot="WR"),
    player("Ladd McConkey", "WR", "LAC", slot="W/R/T"),
    player("Tucker Kraft", "TE", "GB", status="O", slot="TE"),
    player("Cairo Santos", "K", "Chi", slot="K"),
    player("Panthers", "DEF", "Car", slot="DEF"),
]


class FakeClient:
    calls = []

    def get(self, *a):
        raise AssertionError("scanner must only use the read helpers")

    def league_key(self):
        return "461.l.887723"

    def available_players(self, lk, pos, status="A", count=10, **kw):
        self.calls.append((status, pos))
        items = AVAILABLE.get((status, pos), [])
        return {"league": [{}, {"players": collection(items) if items else []}]}

    def roster(self, team_key):
        return {"team": [[{"team_key": team_key}], {"roster": {"0": {"players": collection(ROSTER)}}}]}


def test_needs_flag_out_players_and_thin_depth():
    roster = waivers.parse_roster_now(FakeClient().roster("t"))
    needs = waivers.roster_needs(roster)
    assert "Tucker Kraft O" in needs["TE"] and "0 healthy, want 1" in needs["TE"]
    assert "Jahmyr Gibbs O" in needs["RB"]
    assert "WR" not in needs


def test_scan_ranks_needed_positions_and_trending():
    pickups, needs, available = waivers.scan(client=FakeClient())
    assert {"TE", "RB"} <= set(needs)
    te = pickups[pickups.position == "TE"].player.tolist()
    assert te[0] == "Harold Fannin Jr."  # waivers listed first, rank 1 at TE
    assert "Steelers" in pickups.player.tolist()  # biggest riser
    assert set(available.avail) == {"W", "FA"}


def test_message_says_no_claims():
    pickups, needs, _ = waivers.scan(client=FakeClient())
    title, body = waivers.format_message(pickups, needs)
    assert title.startswith("Waiver scan:") and "TE" in title
    assert "Fannin" in body and "No claims were made" in body


def test_notify_skips_without_topic(monkeypatch):
    from ffa import notify
    monkeypatch.delenv("NTFY_TOPIC", raising=False)
    assert notify.send("t", "b") is False
