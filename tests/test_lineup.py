import pandas as pd

from ffa.analytics.lineup import bench_points, optimal_lineup


def roster():
    rows = [
        ("QB", "QB1", "QB", 20), ("BN", "QB2", "QB", 25),
        ("RB", "RB1", "RB", 10), ("RB", "RB2", "RB", 8), ("BN", "RB3", "RB", 30),
        ("WR", "WR1", "WR", 12), ("WR", "WR2", "WR", 11), ("BN", "WR3", "WR", 9),
        ("TE", "TE1", "TE", 5), ("BN", "TE2", "TE", 15),
        ("W/R/T", "WR4", "WR", 2), ("K", "K1", "K", 7), ("DEF", "D1", "DEF", 4),
        ("IR", "RB9", "RB", 40),
    ]
    df = pd.DataFrame(rows, columns=["slot", "player", "position", "points"])
    df["team_id"], df["week"] = 1, 1
    return df


def test_optimal_lineup_uses_flex_for_best_leftover():
    opt = optimal_lineup(roster())
    assert len(opt) == 9
    assert set(opt.player) == {"QB2", "RB3", "RB1", "WR1", "WR2", "TE2", "WR3", "K1", "D1"}
    assert opt.set_index("player").loc["WR3", "opt_slot"] == "W/R/T"


def test_bench_points_excludes_ir():
    bp = bench_points(roster(), 1).iloc[0]
    assert bp.actual == 20 + 10 + 8 + 12 + 11 + 5 + 2 + 7 + 4
    assert bp.optimal == 25 + 30 + 10 + 12 + 11 + 15 + 9 + 7 + 4
