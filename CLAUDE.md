# Notes for Claude

- **Read-only, always.** Never add code that adds, drops, claims, trades or
  changes a lineup in the Yahoo league. The client in `src/ffa/yahoo.py` must
  stay GET-only (the only POST is the OAuth token exchange). The owner makes
  every league move by hand.
- Never commit `.env` or Yahoo tokens.
- League: DALE!, Yahoo league 887723, 10 teams, 0.5 PPR, 4-pt passing TD.
  Our team is "Dak in a Mattgian", team id 8. Playoffs: 6 teams, weeks 15 to 17,
  seeds 1 and 2 on bye, no reseeding.
- Run `pytest` before pushing. Analytics should work from `data/seed/` alone.
