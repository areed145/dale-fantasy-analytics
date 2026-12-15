# Getting Yahoo Fantasy API access (2026 process)

Since about July 2026, Yahoo only grants Fantasy Sports API access to apps
it has reviewed. The self-serve form at developer.yahoo.com/apps/create/ no
longer offers a Fantasy Sports permission, and creating an app there can
fail with a 403. Reported turnaround is 1 to 8 weeks
([yfpy issue 84](https://github.com/uberfastman/yfpy/issues/84)).

## 1. Apply

Open <https://sports.yahoo.com/developer/access/> while signed in to Yahoo.
Suggested answers (the reviewers close vague applications, so be specific):

- **Product:** Personal analytics for my own fantasy football team in one
  private Yahoo league. A Python script reads standings, weekly scoreboards,
  rosters and available players, then builds reports (weekly scoring vs
  projection, all-play records, playoff odds) and a waiver-wire summary
  that is sent only to me.
- **Data needed:** League settings, standings, weekly scoreboards and
  matchups, team rosters with weekly player points, available players
  (free agents and waivers) with percent owned.
- **Intended users:** Personal, single-league use. Only me.
- **Expected users:** Small (under 1,000).
- **Client ID:** leave blank unless you already have a Yahoo Developer
  Network app.
- **Notes:** Read-only access only. No write access needed; the tool never
  adds, drops, trades or sets lineups.

## 2. After Yahoo replies

1. Sign the DocuSign "API Access and Use Agreement" Yahoo sends.
2. If Yahoo asks, submit your Client ID and App ID at
   <https://sports.yahoo.com/developer/application-confirmation/>.
3. Set the app's redirect URI to `https://localhost:8080`.
4. Continue with "Live Yahoo data" in the README (`ffa auth`, then
   `ffa sync`). The first real `ffa sync` is the true test: some people got
   an "access is live" email before calls actually worked.
