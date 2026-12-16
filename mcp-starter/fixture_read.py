"""An exact, bounded read path for built-in fixtures. No apps, models, or networking."""
from typing import Any

_SCOPE = "synthetic fixture"


def read_fixture_batch(targets: Any) -> dict[str, Any]:
    """Accept only distinct, exact, built-in aliases and return only display status."""
    if type(targets) is not list or not 1 <= len(targets) <= 2:
        return {"status": "unconfirmed", "scope": _SCOPE, "results": []}
    if any(type(x) is not str or x not in ("a", "b") for x in targets):
        return {"status": "unconfirmed", "scope": _SCOPE, "results": []}
    if len(set(targets)) != len(targets):
        return {"status": "unconfirmed", "scope": _SCOPE, "results": []}
    return {
        "status": "verified_fixture_read",
        "scope": _SCOPE,
        "results": [
            {"target": alias, "displayed_status": "ready" if alias == "a" else "waiting"}
            for alias in targets
        ],
    }
