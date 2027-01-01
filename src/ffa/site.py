"""Static HTML dashboard (GitHub Pages). `ffa site --out _site` writes four pages.

Colours match areed145.github.io: warm neutrals and a blue accent in light mode, Grafana's
dark neutrals (#111217 / #181B1F, as in Coconut Barometer) with Synthwave's hot pink accent in dark mode. The page follows the saved theme from the
home page (localStorage "theme", same origin) or the system setting. Beat / missed projection stay
a blue / orange pair, which reads for colour-blind viewers in both modes.
"""
from __future__ import annotations

import datetime as dt
import json
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd

from . import data
from .analytics import league, lineup, playoffs, team
from .config import DATA_DIR, LEAGUE

# CSS custom properties, so charts follow the light/dark theme. SVG takes them through style="".
# Tokens follow STYLE.md in areed145.github.io (Coconut Barometer and the Homelab docs): cyan accent,
# chart series in --chart-1 (cyan) then --chart-2 (pink); +/- deltas in --pos (ok green) and --neg (warn amber).
UP, DOWN, INK, MUTED, LINE = "var(--chart-1)", "var(--chart-2)", "var(--ink)", "var(--muted)", "var(--line)"
# Hand-entered state of the current week (live score, Yahoo projections, roster moves). Optional.
LIVE_PATH = DATA_DIR / "manual" / "live_week.json"
PAGES = [("index.html", "This week"), ("players.html", "Players"), ("league.html", "League"), ("waivers.html", "Waivers")]

CSS = """
:root{--bg:#F6F5F3;--card:#fff;--ink:#1C1917;--muted:#6F6A65;--line:#E4E1DC;--chip:#EFEDE9;--head:#EFEDE9;
--accent:#0063DC;--accent-soft:#E6EFFC;--us:#E6EFFC;--field:#E4E1DC;--pos:#15803D;--neg:#B45309;--tick:#9CA3AF;--on-accent:#fff;--chart-1:#0063DC;--chart-2:#E05A8A;color-scheme:light}
:root[data-theme=dark]{--bg:#111217;--card:#181B1F;--ink:#F3F1EE;--muted:#9FA1AB;--line:#2C2F35;--chip:#22252B;--head:#22252B;
--accent:#36E8FF;--accent-soft:#163237;--us:#163237;--field:#2C2F35;--pos:#4ADE80;--neg:#FBBF24;--tick:#6B6B85;--on-accent:#07191B;--chart-1:#36E8FF;--chart-2:#F17AA6;color-scheme:dark}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#111217;--card:#181B1F;--ink:#F3F1EE;--muted:#9FA1AB;--line:#2C2F35;--chip:#22252B;--head:#22252B;
--accent:#36E8FF;--accent-soft:#163237;--us:#163237;--field:#2C2F35;--pos:#4ADE80;--neg:#FBBF24;--tick:#6B6B85;--on-accent:#07191B;--chart-1:#36E8FF;--chart-2:#F17AA6;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);font:15px/1.45 'DM Sans',system-ui,sans-serif;color:var(--ink)}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
h1,h2,.brand{letter-spacing:-.01em}
header{background:var(--bg);color:var(--ink);border-bottom:1px solid var(--line)}
.home{display:inline-flex;align-items:center;gap:6px;padding:8px 14px;margin-left:-16px;border-radius:999px;color:var(--muted);text-decoration:none;font-weight:500;font-size:14px}
.home:hover{color:var(--ink);background:var(--chip)}
.home img{width:20px;height:20px;border-radius:50%;display:block}
@media (max-width:1100px){.home span{display:none}.home{padding:6px}}
.bar{max-width:1280px;margin:0 auto;padding:0 32px;min-height:60px;display:flex;flex-wrap:wrap;align-items:center;column-gap:24px}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:18px}
nav{display:flex;flex-wrap:wrap;gap:4px;flex-grow:1}
nav a{color:var(--muted);padding:8px 14px;border-radius:999px;text-decoration:none;font-weight:500;font-size:14px}
nav a:hover{color:var(--ink);background:var(--chip)}
nav a[aria-current]{color:var(--accent);background:var(--accent-soft);font-weight:600}
.meta{font-size:13px;color:var(--muted)}
main{max-width:1280px;margin:0 auto;padding:28px 32px 48px;display:flex;flex-direction:column;gap:24px}
.eyebrow{font-size:12px;font-weight:600;color:var(--accent);text-transform:uppercase;letter-spacing:.05em}
h1{margin:4px 0 0;font-size:28px;line-height:1.2}
h2{margin:0 0 4px;font-size:17px}
.sub{font-size:14px;color:var(--muted);margin:0 0 16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 20px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:24px}
.kpi .label{font-size:12px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
.kpi .value{letter-spacing:-.01em;font-size:24px;font-weight:700;margin:4px 0;font-variant-numeric:tabular-nums}
.kpi .note{font-size:13px;color:var(--muted)}
.scroll{overflow-x:auto}
.t{width:100%;border-collapse:separate;border-spacing:0;font-size:14px}
.t th,.t td{padding:10px 12px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
.t thead th{font-size:12px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;background:var(--head)}
.t tbody tr:last-child td{border-bottom:0}
.t .n{text-align:right;font-variant-numeric:tabular-nums}
.us td{background:var(--us);font-weight:600}
.t tbody tr:hover td{background:var(--accent-soft)}
.pill{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:600;background:var(--chip);color:var(--ink)}
.pos{color:var(--pos);font-weight:600}.neg{color:var(--neg);font-weight:600}
.matchup{display:flex;flex-wrap:wrap;align-items:center;gap:24px}
.side{flex:1 1 220px}.side .name{letter-spacing:-.015em;font-size:24px;font-weight:700}
.prob{flex:2 1 320px}
.probbar{display:flex;height:10px;border-radius:999px;overflow:hidden;gap:2px;margin:8px 0}
.legend{display:flex;gap:16px;font-size:13px;color:var(--muted);flex-wrap:wrap;margin-bottom:8px}
.sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:middle}
.filters{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
.filters button{min-height:36px;padding:0 14px;border-radius:999px;border:1px solid var(--field);background:var(--card);color:var(--ink);font:inherit;font-size:14px;cursor:pointer}
.filters button:hover{border-color:var(--accent)}
.filters button[aria-pressed=true]{background:var(--accent);color:var(--on-accent);border-color:var(--accent)}
.bracket{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}
.round h3{font-size:12px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;margin:0 0 8px}
.game{border:1px solid var(--line);border-radius:10px;margin-bottom:12px}
.game div{display:flex;justify-content:space-between;padding:10px 12px;font-size:14px}
.game div+div{border-top:1px solid var(--line)}
select,input{min-height:36px;font:inherit;padding:0 12px;border-radius:6px;border:1px solid var(--field);background:var(--card);color:var(--ink)}
details summary{cursor:pointer;font-size:14px;color:var(--accent);margin-top:12px}
svg text{font-family:'DM Sans',system-ui,sans-serif}
footer{max-width:1280px;margin:0 auto;padding:0 32px 32px;font-size:13px;color:var(--muted)}
@media (max-width:640px){.bar,main{padding-left:16px;padding-right:16px}h1{font-size:24px}.two{grid-template-columns:1fr}}
"""


def f1(x, d=1):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:,.{d}f}"


def signed(x, d=1):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    cls = "pos" if x > 0 else "neg" if x < 0 else ""
    return f'<span class="{cls}">{x:+.{d}f}</span>'.replace("-", "−")


def pct(x):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.0%}"


def page(fname: str, title: str, body: str, ctx: dict, script: str = "") -> str:
    nav = "".join(
        f'<a href="{f}"{" aria-current=\"page\"" if f == fname else ""}>{escape(t)}</a>' for f, t in PAGES
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · Fantasy analytics</title>
<script>try{{var t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,600;9..40,700&display=swap" rel="stylesheet">
<style>{CSS}</style></head>
<body><header><div class="bar"><div class="brand">Fantasy analytics</div>
<a class="home" href="https://areed145.github.io/" title="All of areed145's projects" aria-label="All projects"><img src="https://areed145.github.io/assets/avatar.png" alt="" width="20" height="20"><span>All projects</span></a>
<nav aria-label="Main">{nav}</nav>
<div class="meta">{escape(ctx['team_name'])} · Read-only · Data through week {ctx['through']}</div></div></header>
<main>{body}</main>
<footer>Built {ctx['built']} from Yahoo league data. Read-only: nothing here changes the league.
Source on <a href="https://github.com/areed145/dale-fantasy-analytics">GitHub</a>.</footer>
{script}</body></html>"""


def table(cols: list[tuple[str, bool]], rows: list[list[str]], row_cls: list[str] | None = None, tid: str = "") -> str:
    head = "".join(f'<th scope="col" class="{"n" if num else ""}">{escape(c)}</th>' for c, num in cols)
    body = []
    for i, r in enumerate(rows):
        cls = (row_cls or [""] * len(rows))[i]
        tds = "".join(f'<td class="{"n" if cols[j][1] else ""}">{v}</td>' for j, v in enumerate(r))
        body.append(f'<tr class="{cls}">{tds}</tr>')
    return f'<div class="scroll"><table class="t"{f" id={tid!r}" if tid else ""}><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def weekly_chart(weekly: pd.DataFrame) -> str:
    """Bars for points (blue beat / orange missed) with a projection tick per week."""
    w, h, pl, pr, pt, pb = 1200, 300, 44, 12, 16, 32
    n = len(weekly)
    top = max(weekly.points.max(), weekly.projected.max()) * 1.1
    top = float(np.ceil(top / 25) * 25)
    sx = (w - pl - pr) / n
    bw = min(40, sx * 0.6)
    y = lambda v: pt + (h - pt - pb) * (1 - v / top)  # noqa: E731
    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Points and projection by week">']
    for gv in range(0, int(top) + 1, 25):
        parts.append(f'<line x1="{pl}" x2="{w - pr}" y1="{y(gv):.1f}" y2="{y(gv):.1f}" style="stroke:{LINE}" stroke-width="1"/>'
                     f'<text x="{pl - 8}" y="{y(gv) + 4:.1f}" font-size="12" style="fill:{MUTED}" text-anchor="end">{gv}</text>')
    for i, r in enumerate(weekly.itertuples()):
        cx = pl + sx * i + sx / 2
        col = UP if r.points >= r.projected else DOWN
        y0, y1 = y(0), y(r.points)
        rad = min(4, (y0 - y1) / 2)
        parts.append(
            f'<g><title>Week {r.week}: {r.points:.1f} points, projected {r.projected:.1f} ({r.points - r.projected:+.1f})</title>'
            f'<rect x="{cx - sx / 2:.1f}" y="{pt}" width="{sx:.1f}" height="{h - pt - pb}" fill="transparent"/>'
            f'<path d="M{cx - bw / 2:.1f},{y0:.1f} V{y1 + rad:.1f} q0,-{rad:.1f} {rad:.1f},-{rad:.1f} H{cx + bw / 2 - rad:.1f} '
            f'q{rad:.1f},0 {rad:.1f},{rad:.1f} V{y0:.1f} Z" style="fill:{col}"/>'
            f'<line x1="{cx - bw / 2 - 6:.1f}" x2="{cx + bw / 2 + 6:.1f}" y1="{y(r.projected):.1f}" y2="{y(r.projected):.1f}" style="stroke:{INK}" stroke-width="2"/>'
            f'<text x="{cx:.1f}" y="{h - 10}" font-size="12" style="fill:{MUTED}" text-anchor="middle">W{r.week}</text></g>')
    parts.append("</svg>")
    return "".join(parts)


def diverging_bars(items: list[tuple[str, float]], unit: str = "") -> str:
    m = max(abs(v) for _, v in items) or 1
    rows = []
    for label, v in items:
        wpct = abs(v) / m * 50
        col = UP if v >= 0 else DOWN
        left = 50 if v >= 0 else 50 - wpct
        rows.append(
            f'<div style="display:grid;grid-template-columns:72px 1fr 64px;align-items:center;gap:12px;font-size:14px" title="{escape(label)}: {v:+.2f}{unit}">'
            f'<div style="font-weight:600">{escape(label)}</div>'
            f'<div style="position:relative;height:18px"><div style="position:absolute;left:50%;top:-2px;bottom:-2px;width:1px;background:var(--tick)"></div>'
            f'<div style="position:absolute;left:{left:.1f}%;width:{wpct:.1f}%;top:2px;bottom:2px;background:{col};border-radius:4px"></div></div>'
            f'<div class="n" style="text-align:right">{signed(v, 2)}</div></div>')
    return f'<div style="display:flex;flex-direction:column;gap:10px">{"".join(rows)}</div>'



def live_matchup(live: dict, models: dict, names: dict, team_id: int, my_seed: int | None) -> str:
    """Matchup card from the hand-entered current week: live score, Yahoo projections, blended odds."""
    opp = live["opp_team_id"]
    my_proj, opp_proj = live.get("my_proj"), live.get("opp_proj")
    p = playoffs.win_prob(models[team_id], models[opp], my_proj, opp_proj)

    def side(tid, seed, pts, proj, right=False):
        seed_txt = f"{seed} seed" if seed else ""
        score = f"{f1(pts, 2)} now · " if pts is not None else ""
        return (f'<div class="side"{" style=\"text-align:right\"" if right else ""}><div class="kpi"><div class="label">{seed_txt}</div></div>'
                f'<div class="name">{escape(names[tid])}</div>'
                f'<div class="note sub" style="margin:4px 0 0">{score}{f1(proj, 2)} projected</div></div>')

    opp_seed = live.get("opp_seed") or {4: 5, 5: 4, 3: 6, 6: 3}.get(live.get("seed") or my_seed)
    projection_gap = ""
    if my_proj is not None and opp_proj is not None:
        gap = my_proj - opp_proj
        projection_gap = f'<div class="sub" style="margin:0">Yahoo has us {abs(gap):.1f} {"ahead" if gap >= 0 else "behind"} on projections. Odds blend those projections with each team\'s season scoring.</div>'
    rnd = live.get("round", "").lower()
    head = ("Win this one and we&#39;re in the semis" if "quarter" in rnd else
            "Win this one and we&#39;re in the final" if "semi" in rnd else
            "Win this one for third place" if "third" in rnd or "3rd" in rnd else
            "Win this one for the title" if "final" in rnd else escape(live.get("round", "This week")))
    return f"""<div><div class="eyebrow">Week {live['week']} · {escape(live.get('round', ''))} · as of {escape(live.get('as_of', ''))}</div>
<h1>{head}</h1></div>
<section class="card matchup" aria-label="Matchup">
{side(team_id, live.get('seed') or my_seed, live.get('my_points'), my_proj)}
<div class="prob"><div class="legend"><span><span class="sw" style="background:{UP}"></span>Us {pct(p)}</span><span><span class="sw" style="background:{DOWN}"></span>Them {pct(1 - p)}</span></div>
<div class="probbar" role="img" aria-label="Win probability {pct(p)}"><div style="width:{p * 100:.1f}%;background:{UP}"></div><div style="flex:1;background:{DOWN}"></div></div>
{projection_gap}</div>
{side(opp, opp_seed, live.get('opp_points'), opp_proj, right=True)}</section>"""

def build(out: Path, season: int = LEAGUE.season, team_id: int = LEAGUE.my_team_id) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    st = data.starters(season, team_id)
    stand = data.standings(season)
    mu = data.matchups(season)
    ro = data.rosters(season)
    me_row = stand[stand.team_id == team_id].iloc[0]
    reg = mu[mu.week <= LEAGUE.regular_season_weeks] if not mu.empty else mu
    models = playoffs.models_from_matchups(reg) if not reg.empty else playoffs.models_from_standings(stand)
    seeds = stand.sort_values("rank").team_id.head(LEAGUE.playoff_teams).tolist()
    odds = playoffs.simulate_bracket(seeds, models)
    weekly = team.weekly_summary(st)
    trends = team.player_trends(st)
    slots = team.slot_strength(st)
    ctx = {"team_name": me_row.team_name, "through": int(st.week.max()), "built": f"{dt.date.today():%b %d, %Y}"}
    names = dict(zip(stand.team_id, stand.team_name))
    my_seed = seeds.index(team_id) + 1 if team_id in seeds else None
    written = []

    def write(fname, title, body, script=""):
        p = out / fname
        p.write_text(page(fname, title, body, ctx, script))
        written.append(p)

    # ---- This week -----------------------------------------------------
    live = json.loads(LIVE_PATH.read_text()) if LIVE_PATH.exists() else None
    opp_by_seed = {1: None, 2: None, 3: 6, 4: 5, 5: 4, 6: 3}
    opp_seed = opp_by_seed.get(my_seed)
    body = []
    if live and live.get("opp_team_id") in names:
        body.append(live_matchup(live, models, names, team_id, my_seed))
    elif opp_seed:
        opp = seeds[opp_seed - 1]
        p = playoffs.win_prob(models[team_id], models[opp])
        body.append(f"""<div><div class="eyebrow">Week {LEAGUE.playoff_weeks[0]} · Playoff quarterfinal</div>
<h1>{'Win this one and we&#39;re in the semis'}</h1></div>
<section class="card matchup" aria-label="Matchup">
<div class="side"><div class="kpi"><div class="label">{my_seed} seed</div></div><div class="name">{escape(names[team_id])}</div>
<div class="note sub" style="margin:4px 0 0">{f1(models[team_id].mean)} expected</div></div>
<div class="prob"><div class="legend"><span><span class="sw" style="background:{UP}"></span>Us {pct(p)}</span><span><span class="sw" style="background:{DOWN}"></span>Them {pct(1 - p)}</span></div>
<div class="probbar" role="img" aria-label="Win probability {pct(p)}"><div style="width:{p * 100:.1f}%;background:{UP}"></div><div style="flex:1;background:{DOWN}"></div></div>
<div class="sub" style="margin:0">From each team's regular-season scoring (mean shrunk toward the league average, plus its week-to-week spread).</div></div>
<div class="side" style="text-align:right"><div class="kpi"><div class="label">{opp_seed} seed</div></div><div class="name">{escape(names[opp])}</div>
<div class="note sub" style="margin:4px 0 0">{f1(models[opp].mean)} expected</div></div></section>""")
    else:
        body.append(f'<div><div class="eyebrow">{escape(names[team_id])}</div><h1>Season dashboard</h1></div>')

    c = team.consistency(weekly)
    mine = odds[odds.team_id == team_id]
    weak = slots.iloc[0]
    rec = f"{int(me_row.wins)}-{int(me_row.losses)}" + (f"-{int(me_row.ties)}" if me_row.ties else "")
    tiles = [
        ("Regular season", live["record"], f"Final · {live.get('seed', my_seed)} seed") if live and live.get("record") else
        ("Regular season", rec, f"{int(me_row['rank'])}th · {f1(me_row.points_for, 0)} points for"),
        ("Points per week", f1(c["mean"]), f"{abs(c['mean'] - c['avg_projected']):.1f} {'over' if c['mean'] >= c['avg_projected'] else 'under'} projection"),
        ("Title", "Out", escape(live["title_result"].split(": ", 1)[-1]).capitalize()) if live and live.get("title_result") else
        ("Title odds" + (" before the playoffs" if live else ""), pct(mine.champion.iloc[0]) if len(mine) else "–",
         f"Semis {pct(mine.semifinal.iloc[0])} · Final {pct(mine.final.iloc[0])}" if len(mine) else "Not in the playoffs"),
        ("Weakest slot", escape(weak.slot), f"{abs(weak['diff']):.1f} {'under' if weak['diff'] < 0 else 'over'} projection a week"),
    ]
    body.append('<section class="grid" aria-label="Season summary">' + "".join(
        f'<div class="card kpi"><div class="label">{a}</div><div class="value">{b}</div><div class="note">{n}</div></div>' for a, b, n in tiles) + "</section>")

    wk_rows = [[f"Week {r.week}", f1(r.points, 2), f1(r.projected, 2), signed(r.diff, 2)] for r in weekly.itertuples()]
    body.append(f"""<section class="card"><h2>Points vs projection, weeks {int(weekly.week.min())} to {int(weekly.week.max())}</h2>
<p class="sub">Boom weeks (≥{f1(c['boom_threshold'])}): {', '.join(map(str, c['boom_weeks']))}. Bust weeks (≤{f1(c['bust_threshold'])}): {', '.join(map(str, c['bust_weeks']))}.</p>
<div class="legend"><span><span class="sw" style="background:{UP}"></span>Beat projection</span><span><span class="sw" style="background:{DOWN}"></span>Missed projection</span><span><span class="sw" style="background:{INK};height:2px"></span>Projection</span></div>
{weekly_chart(weekly)}
<details><summary>Show as a table</summary>{table([("Week", False), ("Points", True), ("Projected", True), ("+/−", True)], wk_rows)}</details></section>""")

    best = trends[trends.starts >= 3].iloc[0]
    worst = trends[trends.starts >= 3].iloc[-1]
    notes = [
        (f"{escape(best.player)} carries the team", f"{signed(best.diff_per_start)} points over projection a start across {int(best.starts)} starts."),
        (f"{escape(worst.player)} keeps missing", f"{signed(worst.diff_per_start)} a start across {int(worst.starts)} starts. Lean elsewhere when it's close."),
        (f"{escape(weak.slot)} is the weak spot", f"Your {escape(weak.slot)} slot averages {f1(weak.avg_pts)} against {f1(weak.avg_proj)} projected."),
    ]
    if live and live.get("moves"):
        notes.insert(0, (f"Roster moves for week {live['week']}", "; ".join(escape(m) for m in live["moves"]) + "."))
    if live and live.get("last_week"):
        notes.insert(0, ("Last week", escape(live["last_week"]) + "."))
    if not ro.empty:
        bp = lineup.bench_points(ro, team_id)
        notes.append(("Points left on the bench", f"{f1(bp.left_on_bench.sum())} over weeks {int(bp.week.min())} to {int(bp.week.max())}; lineup efficiency {pct(bp.actual.sum() / bp.optimal.sum())}."))
    body.append('<section class="card"><h2>Heads up</h2><div class="grid">' + "".join(
        f'<div><div style="font-weight:600;margin-bottom:4px">{a}</div><div class="sub" style="margin:0">{b}</div></div>' for a, b in notes) + "</div></section>")
    write("index.html", "This week", "".join(body))

    # ---- Players --------------------------------------------------------
    tr = trends[trends.starts >= 2]
    rows, cls = [], []
    for r in tr.itertuples():
        grp = "KDEF" if r.position in ("K", "DEF") else r.position
        rows.append([escape(r.player), escape(r.position), str(int(r.starts)), f1(r.avg_pts), f1(r.avg_proj),
                     signed(r.diff_per_start), pct(r.beat_rate)])
        cls.append(f"pos-{grp}")
    filt = "".join(f'<button type="button" data-f="{k}" aria-pressed="{str(k == "all").lower()}">{lbl}</button>'
                   for k, lbl in [("all", "All"), ("QB", "QB"), ("RB", "RB"), ("WR", "WR"), ("TE", "TE"), ("KDEF", "K / DEF")])
    hc = team.hot_cold(st)
    hc_rows = [[escape(r.player), f1(r.season_avg), f1(r.last_4_avg), signed(r.trend)] for r in hc.itertuples()]
    body = [f"""<div><div class="eyebrow">Weeks {int(st.week.min())} to {int(st.week.max())} · starters only</div><h1>Who beats their projection</h1></div>
<section class="card"><h2>Player trends</h2><p class="sub">Sorted by points over projection per start. Players with one start are hidden.</p>
<div class="filters" role="group" aria-label="Filter by position">{filt}</div>
{table([("Player", False), ("Pos", False), ("Starts", True), ("Avg pts", True), ("Avg proj", True), ("+/− per start", True), ("Beat proj", True)], rows, cls, "trends")}</section>
<div class="two"><section class="card"><h2>Hot and cold</h2><p class="sub">Last 4 starts against season average.</p>
{table([("Player", False), ("Season", True), ("Last 4", True), ("Trend", True)], hc_rows)}</section>
<section class="card"><h2>Slot strength</h2><p class="sub">Average points over or under projection, per slot per week.</p>
{diverging_bars([(r.slot, float(r.diff)) for r in slots.sort_values('diff').itertuples()])}</section></div>"""]
    script = """<script>
document.querySelectorAll('.filters button').forEach(b=>b.addEventListener('click',()=>{
 document.querySelectorAll('.filters button').forEach(x=>x.setAttribute('aria-pressed',x===b));
 const f=b.dataset.f;document.querySelectorAll('#trends tbody tr').forEach(r=>{r.hidden=!(f==='all'||r.classList.contains('pos-'+f))});}));
</script>"""
    write("players.html", "Players", "".join(body), script)

    # ---- League ---------------------------------------------------------
    o = odds.set_index("seed")
    sn = lambda s: f"{s} · {escape(o.loc[s, 'team_name'])}"  # noqa: E731
    qf = lambda a, b: (f'<div class="game"><div><span>{sn(a)}</span><span class="n">{pct(o.loc[a, "semifinal"])}</span></div>'  # noqa: E731
                       f'<div><span>{sn(b)}</span><span class="n">{pct(o.loc[b, "semifinal"])}</span></div></div>')
    bracket = f"""<div class="bracket">
<div class="round"><h3>Week {LEAGUE.playoff_weeks[0]} · Quarterfinals</h3>{qf(4, 5)}{qf(3, 6)}</div>
<div class="round"><h3>Week {LEAGUE.playoff_weeks[1]} · Semifinals</h3>
<div class="game"><div><span>{sn(1)}</span><span class="pill">Bye</span></div><div><span>Winner of 4 v 5</span></div></div>
<div class="game"><div><span>{sn(2)}</span><span class="pill">Bye</span></div><div><span>Winner of 3 v 6</span></div></div></div>
<div class="round"><h3>Week {LEAGUE.playoff_weeks[2]} · Final</h3><div class="game"><div><span>Champion</span><span>Us: {pct(o.loc[my_seed, 'champion']) if my_seed else '–'}</span></div></div></div></div>"""
    orows = [[str(r.seed), escape(r.team_name), pct(r.semifinal), pct(r.final), pct(r.champion)] for r in odds.itertuples()]
    ocls = ["us" if r.team_id == team_id else "" for r in odds.itertuples()]
    opts = "".join(f'<option value="{t}">{escape(names[t])}</option>' for t in sorted(models, key=lambda t: names[t]) if t != team_id)
    mjs = json.dumps({str(k): {"m": round(v.mean, 2), "s": round(v.sd, 2)} for k, v in models.items()})
    body = [f"""<div><div class="eyebrow">DALE! · {LEAGUE.num_teams} teams · {LEAGUE.playoff_teams} make the playoffs</div><h1>League and playoffs</h1></div>
<section class="card"><h2>Bracket</h2><p class="sub">Seeds 1 and 2 on bye · no reseeding. Percentages are each team's chance to reach the semifinal.</p>{bracket}</section>
<div class="two"><section class="card"><h2>Playoff odds</h2><p class="sub">20,000 simulated brackets from each team's regular-season scoring.</p>
{table([("Seed", True), ("Team", False), ("Semifinal", True), ("Final", True), ("Champion", True)], orows, ocls)}</section>
<section class="card"><h2>Matchup odds</h2><p class="sub">Our chance to beat any team in one week, optionally blended with Yahoo projections.</p>
<div style="display:flex;flex-direction:column;gap:12px;max-width:420px">
<label>Opponent<br><select id="opp">{opts}</select></label>
<label>Our projection (optional)<br><input id="mp" type="number" step="0.1" ></label>
<label>Their projection (optional)<br><input id="op" type="number" step="0.1" ></label>
<div class="kpi"><div class="label">Chance we win</div><div class="value" id="wp">–</div></div></div></section></div>"""]
    script = f"""<script>
const M={mjs}, ME="{team_id}";
function erf(x){{const t=1/(1+.3275911*Math.abs(x));const y=1-(((((1.061405429*t-1.453152027)*t)+1.421413741)*t-.284496736)*t+.254829592)*t*Math.exp(-x*x);return x>=0?y:-y}}
function upd(){{const o=document.getElementById('opp').value,a=M[ME],b=M[o];let ma=a.m,mb=b.m;
 const mp=parseFloat(document.getElementById('mp').value),op=parseFloat(document.getElementById('op').value);
 if(!isNaN(mp))ma=(ma+mp)/2; if(!isNaN(op))mb=(mb+op)/2;
 const p=.5*(1+erf((ma-mb)/(Math.sqrt(a.s*a.s+b.s*b.s)*Math.SQRT2)));document.getElementById('wp').textContent=Math.round(p*100)+'%';}}
['opp','mp','op'].forEach(i=>document.getElementById(i).addEventListener('input',upd));
{f"document.getElementById('opp').value='{seeds[opp_seed - 1]}';" if opp_seed else ""}upd();
</script>"""
    if not reg.empty:
        ap = league.all_play(reg).set_index("team_id")
        wk = sorted(reg.week.unique())
        srows, scls = [], []
        for r in stand.sort_values("rank").itertuples():
            a = ap.loc[r.team_id] if r.team_id in ap.index else None
            status = "Bye" if r.rank <= 2 else "In" if r.rank <= LEAGUE.playoff_teams else "Out"
            srows.append([str(r.rank), escape(r.team_name) + (' <span class="pill">Us</span>' if r.team_id == team_id else ""),
                          f"{r.wins}-{r.losses}", f1(r.points_for, 2),
                          pct(a.ap_pct) if a is not None else "–", signed(a.luck) if a is not None else "–", status])
            scls.append("us" if r.team_id == team_id else "")
        pr = league.power_rankings(reg)
        prow = [[str(i), escape(r.team_name), f1(r.power, 2), pct(r.ap_pct), f1(r.recent_avg)] for i, r in zip(pr.index, pr.itertuples())]
        bench = []
        for tid in sorted(ro.team_id.unique()):
            bp = lineup.bench_points(ro[ro.week.isin(wk)], tid)
            bench.append((names.get(tid, str(tid)), bp.left_on_bench.sum(), bp.actual.sum() / bp.optimal.sum()))
        bench.sort(key=lambda x: -x[2])
        brow = [[escape(n), f1(l), pct(e)] for n, l, e in bench]
        body.append(f"""<section class="card"><h2>Standings, all-play and luck</h2>
<p class="sub">Standings through week {int(stand.through_week.max()) if 'through_week' in stand else '–'}. All-play and luck cover weeks {wk[0]} to {wk[-1]}: all-play is your record if you played every team every week; luck is actual wins minus all-play expected wins.</p>
{table([("Rank", True), ("Team", False), ("W-L", False), ("Points for", True), ("All-play", True), ("Luck (wins)", True), ("Playoffs", False)], srows, scls)}</section>
<div class="two"><section class="card"><h2>Power rankings</h2><p class="sub">All-play strength blended with the last 3 weeks of scoring.</p>
{table([("Rank", True), ("Team", False), ("Power", True), ("All-play", True), ("Last 3 avg", True)], prow)}</section>
<section class="card"><h2>Lineup efficiency</h2><p class="sub">Points started as a share of the best possible lineup, weeks {wk[0]} to {wk[-1]}.</p>
{table([("Team", False), ("Left on bench", True), ("Efficiency", True)], brow)}</section></div>""")
    write("league.html", "League", "".join(body), script)

    # ---- Waivers --------------------------------------------------------
    wpath = DATA_DIR / "synced" / "waivers_latest.json"
    body = ['<div><div class="eyebrow">Read-only scanner</div><h1>Waivers</h1></div>']
    if wpath.exists():
        w = json.loads(wpath.read_text())
        need_html = "".join(f'<div class="card"><div class="eyebrow">{escape(p)}</div><div class="sub" style="margin:4px 0 0">{escape("; ".join(why))}</div></div>'
                            for p, why in w["needs"].items())
        prow = [[escape(p["player"]) + f' <span class="sub">{escape(p["nfl_team"])}</span>', escape(p["position"]),
                 "Waivers" if p.get("avail") == "W" else "Free agent", f1(p.get("pct_owned"), 0) + "%", escape(p["reason"])] for p in w["pickups"]]
        body.append(f'<p class="sub">Last scan {escape(w["scanned"])}. This page only reads the league; every add, drop and claim is made by hand in Yahoo.</p>'
                    f'<section class="grid">{need_html}</section><section class="card"><h2>Free agents that fit a need</h2>'
                    + table([("Player", False), ("Pos", False), ("Status", False), ("Owned", True), ("Why", False)], prow) + "</section>")
    else:
        body.append("""<section class="card"><h2>Waiting on Yahoo API access</h2>
<p class="sub" style="margin:0">The scanner checks free agents and waivers against your roster's needs and sends a phone alert on Tuesday and Saturday mornings.
It needs Yahoo's Fantasy API, which Yahoo is still approving for this app. This page fills in after the first scan.</p></section>""")
    write("waivers.html", "Waivers", "".join(body))
    (out / ".nojekyll").write_text("")
    return written
