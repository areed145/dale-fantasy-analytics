# DALE! fantasy analytics

Analytics, tools and reports for **Dak in a Mattgian** in the **DALE!** league
(Yahoo Fantasy Football, league 887723, 10 teams, 0.5 PPR).

> **Read-only by design.** Nothing here adds, drops, claims, trades or sets a
> lineup. The Yahoo client only sends GET requests and asks for the
> "Fantasy Sports: Read" permission. League moves are always made by hand.

## What's in it

| Tool | What it tells you |
|---|---|
| Weekly summary | Points vs projection every week, boom and bust weeks |
| Player trends | Starts, average points, points over projection per start, how often each player beats projection |
| Slot strength | Which lineup slot (QB, RB, WR, TE, flex, K, DEF) is underperforming |
| Hot and cold | Last 4 starts vs season average |
| Bench points | Optimal lineup each week and points left on the bench (needs `ffa sync`) |
| All-play and luck | Record if you played everyone every week, and how much the schedule helped or hurt (needs `ffa sync`) |
| Power rankings | All-play strength blended with recent scoring (needs `ffa sync`) |
| Matchup odds | Win probability against any team, optionally blended with Yahoo projections |
| Playoff odds | Monte Carlo of the 6-team bracket (seeds 1 and 2 on bye, no reseeding) |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

ffa report            # writes reports/report-YYYY-MM-DD.md
ffa odds              # playoff odds
ffa matchup 2 --my-proj 120 --opp-proj 103   # vs BrentC's Team
ffa waivers           # needs Yahoo keys (below)
pytest
```

Out of the box everything runs on `data/seed/`, which was built from the
2026 season notes (our starters and projections for weeks 1 to 14, and the
standings through week 13).

## Live Yahoo data

1. Sign in to Yahoo and open <https://developer.yahoo.com/apps/create/>.
   - Application Name: `dale-fantasy-analytics` (any name works)
   - Application Type: **Installed Application**
   - Description, Home Page URL: leave blank
   - Redirect URI(s): `https://localhost:8080`
   - API Permissions: tick **Fantasy Sports**, leave **Read** selected
   - Click **Create App**, then copy the **Client ID** and **Client Secret**.
2. `cp .env.example .env` and paste them after `YAHOO_CLIENT_ID=` and
   `YAHOO_CLIENT_SECRET=`.
3. `ffa auth`. Open the link it prints, click **Agree**, and paste back the
   address your browser lands on (`https://localhost:8080/?code=...`; the page
   itself shows an error, which is expected). The token is saved to
   `~/.ffa/yahoo_token.json`, outside the repo, and the refresh token is
   printed for GitHub Actions.
4. `ffa sync` (every week through the current one, or `--weeks 1-14`) pulls standings, every scoreboard and every team's
   roster with points into `data/synced/`. After that, reports include
   bench points, all-play, luck and power rankings for the whole league.

Yahoo's API doesn't return per-player projections, so projection columns
come from the seed data where available.

## Automations (GitHub Actions)

Both workflows are read-only against Yahoo. Run either by hand from the
repo's **Actions** tab with **Run workflow**.

| Workflow | When | What |
|---|---|---|
| `waiver scan` | Tue 7 AM and Sat 8 AM Central | Scans free agents and waivers at every position, matches them to roster needs (players out, thin depth, weakest slot), sends a phone notification, and attaches the full list to the run |
| `weekly backfill` | Tue 4 AM Central | Pulls every week through the current one, rebuilds the report as `reports/latest.md`, commits it, and notifies you |
| `tests` | every push | `pytest` |

### Secrets

Add these under **Settings > Secrets and variables > Actions > New repository secret**:

| Name | Value |
|---|---|
| `YAHOO_CLIENT_ID` | From your Yahoo app |
| `YAHOO_CLIENT_SECRET` | From your Yahoo app |
| `YAHOO_REFRESH_TOKEN` | Printed by `ffa auth` |
| `NTFY_TOPIC` | Your ntfy topic name (below) |

### Phone notifications (ntfy, free)

1. Install **ntfy** from the App Store or Google Play.
2. Tap **+** and subscribe to a long, hard-to-guess topic name, for example
   `dale-ffa-` followed by random characters. Anyone who knows the name can
   read the messages, so treat it like a password.
3. Save the same name as the `NTFY_TOPIC` secret.
4. Test from your laptop: `NTFY_TOPIC=your-topic python -c "from ffa.notify import send; send('test', 'hello')"`.

## Layout

```
src/ffa/
  config.py          league settings (env overridable)
  yahoo.py           GET-only Yahoo client + OAuth
  sync.py            Yahoo JSON -> CSV
  data.py            loads synced data, falls back to seed
  analytics/
    team.py          weekly, player trends, slots, consistency, hot/cold
    lineup.py        optimal lineup, bench points
    league.py        all-play, luck, power rankings, high scores
    playoffs.py      win probability, bracket simulation
  waivers.py         read-only waiver scanner
  notify.py          ntfy push notifications
  report.py          Markdown report
  cli.py             `ffa` command
data/seed/           hand-entered 2026 data
scripts/             one-off helpers (seed builder)
tests/               pytest, with Yahoo-shaped JSON fixtures
```

## Ideas for next

- Weekly start/sit helper using matchup and recent form
- Head-to-head history and rivalry tables across seasons
- HTML dashboard with charts
