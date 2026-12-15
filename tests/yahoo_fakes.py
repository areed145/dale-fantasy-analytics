"""Builders for Yahoo-shaped JSON, used by fake clients in tests."""


def player(name, pos, team, status="", pct=None, delta=None, slot=None, points=None):
    meta = [{"player_key": f"p.{name}"}, {"name": {"full": name}}, {"editorial_team_abbr": team},
            {"display_position": pos}]
    if status:
        meta.append({"status": status})
    parts = [meta]
    if pct is not None:
        parts.append({"percent_owned": [{"coverage_type": "week"}, {"value": str(pct)}, {"delta": str(delta or 0)}]})
    if slot:
        parts.append({"selected_position": [{"coverage_type": "week"}, {"position": slot}]})
    if points is not None:
        parts.append({"player_points": {"total": str(points)}})
    return {"player": parts}


def collection(items):
    out = {str(i): it for i, it in enumerate(items)}
    out["count"] = len(items)
    return out
