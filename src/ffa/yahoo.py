"""Read-only Yahoo Fantasy Sports API client.

This client only ever issues GET requests against the Fantasy API. It has no
methods for adds, drops, waiver claims, trades or lineup changes, on purpose:
nothing in the league should change without the team owner doing it by hand.

Setup (one time):
1. Since mid-2026 Yahoo requires approval for Fantasy API access. Follow
   docs/yahoo-api-access.md, then use the approved app's keys.
2. Put the keys in ``.env``::

       YAHOO_CLIENT_ID=...
       YAHOO_CLIENT_SECRET=...

3. Run ``ffa auth``, approve in the browser, then paste the address the
   browser lands on (https://localhost:8080/?code=...). The page won't load;
   that's expected, only the code in the address matters.
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.parse
from pathlib import Path
from typing import Any

import requests

from .config import LEAGUE, TOKEN_PATH

AUTH_URL = "https://api.login.yahoo.com/oauth2/request_auth"
TOKEN_URL = "https://api.login.yahoo.com/oauth2/get_token"
API_BASE = "https://fantasysports.yahooapis.com/fantasy/v2"
REDIRECT_URI = os.environ.get("YAHOO_REDIRECT_URI", "https://localhost:8080")


class YahooAuthError(RuntimeError):
    pass


class YahooAccessError(RuntimeError):
    """Signed in fine, but Yahoo refused the Fantasy API call."""


def _client_creds() -> tuple[str, str]:
    cid = os.environ.get("YAHOO_CLIENT_ID")
    secret = os.environ.get("YAHOO_CLIENT_SECRET")
    if not cid or not secret:
        raise YahooAuthError("Set YAHOO_CLIENT_ID and YAHOO_CLIENT_SECRET in .env (see README).")
    return cid, secret


def authorize_url() -> str:
    cid, _ = _client_creds()
    q = urllib.parse.urlencode({"client_id": cid, "redirect_uri": REDIRECT_URI, "response_type": "code", "scope": "fspt-r"})
    return f"{AUTH_URL}?{q}"


def _token_request(data: dict[str, str]) -> dict[str, Any]:
    cid, secret = _client_creds()
    basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
    r = requests.post(
        TOKEN_URL,
        data={"redirect_uri": REDIRECT_URI, **data},
        headers={"Authorization": f"Basic {basic}"},
        timeout=30,
    )
    if r.status_code != 200:
        raise YahooAuthError(f"Token request failed ({r.status_code}): {r.text[:200]}")
    tok = r.json()
    tok["expires_at"] = time.time() + int(tok.get("expires_in", 3600)) - 60
    return tok


def extract_code(pasted: str) -> str:
    """Accept either the bare code or the full redirect URL containing ?code=..."""
    pasted = pasted.strip()
    if "code=" in pasted:
        return urllib.parse.parse_qs(urllib.parse.urlparse(pasted).query)["code"][0]
    return pasted


def exchange_code(code: str, path: Path = TOKEN_PATH) -> dict[str, Any]:
    tok = _token_request({"grant_type": "authorization_code", "code": extract_code(code)})
    _save_token(tok, path)
    return tok


def _save_token(tok: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(tok))
    path.chmod(0o600)


class YahooClient:
    """GET-only wrapper around the Fantasy Sports API (JSON format)."""

    def __init__(self, token_path: Path = TOKEN_PATH, session: requests.Session | None = None):
        self.token_path = token_path
        self.session = session or requests.Session()
        if token_path.exists():
            self._token = json.loads(token_path.read_text())
        elif os.environ.get("YAHOO_REFRESH_TOKEN"):
            # CI: start from a refresh token stored as a secret; never written to the repo.
            self._token = {"refresh_token": os.environ["YAHOO_REFRESH_TOKEN"], "expires_at": 0}
        else:
            raise YahooAuthError("No Yahoo token found. Run `ffa auth` or set YAHOO_REFRESH_TOKEN.")

    def _access_token(self) -> str:
        if time.time() >= self._token.get("expires_at", 0):
            refreshed = _token_request(
                {"grant_type": "refresh_token", "refresh_token": self._token["refresh_token"]}
            )
            refreshed.setdefault("refresh_token", self._token["refresh_token"])
            self._token = refreshed
            if self.token_path.exists():
                _save_token(refreshed, self.token_path)
        return self._token["access_token"]

    def get(self, resource: str) -> dict[str, Any]:
        url = f"{API_BASE}/{resource.lstrip('/')}"
        r = self.session.get(
            url,
            params={"format": "json"},
            headers={"Authorization": f"Bearer {self._access_token()}"},
            timeout=30,
        )
        if r.status_code in (401, 403):
            detail = (r.headers.get("WWW-Authenticate", "") + " " + r.text[:300]).strip()
            raise YahooAccessError(
                f"Yahoo refused {url} with {r.status_code}.\nYahoo said: {detail}\n\n"
                "Sign-in worked, so this usually means Yahoo hasn't finished approving this app for "
                "the Fantasy API. See docs/yahoo-api-access.md, step 2."
            )
        r.raise_for_status()
        return r.json()["fantasy_content"]

    # -- resources -----------------------------------------------------------

    def game_key(self, season: int = LEAGUE.season) -> str:
        fc = self.get(f"games;game_codes=nfl;seasons={season}")
        return str(_merge(fc["games"]["0"]["game"])["game_key"])

    def league_key(self, season: int = LEAGUE.season, league_id: str = LEAGUE.league_id) -> str:
        return f"{self.game_key(season)}.l.{league_id}"

    def league_meta(self, league_key: str) -> dict[str, Any]:
        """League settings incl. current_week, start_week, end_week, is_finished."""
        return _merge(self.get(f"league/{league_key}")["league"])

    def available_players(self, league_key: str, position: str, status: str = "A",
                          sort: str = "AR", sort_type: str = "lastmonth", count: int = 10) -> dict[str, Any]:
        """Unowned players. status: A (all available), FA (free agents), W (on waivers).
        sort=AR is Yahoo's actual-performance rank over ``sort_type``."""
        return self.get(
            f"league/{league_key}/players;status={status};position={position};"
            f"sort={sort};sort_type={sort_type};count={count}/percent_owned"
        )

    def roster(self, team_key: str) -> dict[str, Any]:
        """Current roster with injury status."""
        return self.get(f"team/{team_key}/roster")

    def standings(self, league_key: str) -> dict[str, Any]:
        return self.get(f"league/{league_key}/standings")

    def scoreboard(self, league_key: str, week: int) -> dict[str, Any]:
        return self.get(f"league/{league_key}/scoreboard;week={week}")

    def roster_with_points(self, team_key: str, week: int) -> dict[str, Any]:
        return self.get(f"team/{team_key}/roster;week={week}/players/stats;type=week;week={week}")


# -- Yahoo JSON helpers -------------------------------------------------------
# Yahoo's JSON is a translation of XML: objects arrive as lists of one-key
# dicts (sometimes nested one level, sometimes padded with empty lists), and
# collections arrive as {"0": {...}, "1": {...}, "count": N}.


def _merge(parts: Any) -> dict[str, Any]:
    """Flatten Yahoo's list-of-fragments into one dict."""
    out: dict[str, Any] = {}
    if isinstance(parts, dict):
        return dict(parts)
    for p in parts:
        if isinstance(p, list):
            out.update(_merge(p))
        elif isinstance(p, dict):
            out.update(p)
    return out


def _items(collection: dict[str, Any], key: str) -> list[Any]:
    """Return the values of a Yahoo collection ({"0": {key: ...}, "count": N})."""
    n = int(collection.get("count", 0))
    return [collection[str(i)][key] for i in range(n)]
