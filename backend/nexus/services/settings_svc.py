from copy import deepcopy

from sqlalchemy.orm import Session

from ..models import Setting

DEFAULTS: dict[str, dict] = {
    "general": {"workspace_name": "NEXUS", "owner_name": ""},
    "retrieval": {"limit": 8, "min_similarity": 0.5, "similarity_window": 0.12, "graph_depth": 1, "max_context_chars": 12000},
    "memory": {"auto_episodic": True, "auto_extract": True, "agent_writes_require_approval": True,
               "duplicate_threshold": 0.92, "related_threshold": 0.8, "stale_days": 180},
    "routing": {"default_provider_id": None, "fast_model": None, "complex_model": None,
                "complex_threshold_chars": 600},
    "privacy": {"send_sensitive_to_external": False},
    "agents": {"max_delegation_depth": 2, "max_delegations_per_run": 4, "max_tool_calls_per_run": 12},
    "notifications": {"on_approval": True, "on_failure": True, "on_agent_complete": False, "on_deadline": True,
                      "on_workflow": True, "on_integration_error": True, "on_memory_review": True},
}


def get(db: Session, key: str) -> dict:
    row = db.get(Setting, key)
    return {**deepcopy(DEFAULTS.get(key, {})), **(row.value if row else {})}


def put(db: Session, key: str, value: dict) -> dict:
    if key not in DEFAULTS:
        raise KeyError(key)
    value = {k: v for k, v in value.items() if k in DEFAULTS[key]}
    for k, v in value.items():
        want = DEFAULTS[key][k]
        # bool is an int subclass, so check it first; None defaults accept null or any id/name.
        ok = (isinstance(v, bool) if isinstance(want, bool) else
              isinstance(v, int) and not isinstance(v, bool) if isinstance(want, int) else
              isinstance(v, (int, float)) and not isinstance(v, bool) if isinstance(want, float) else
              isinstance(v, str) if isinstance(want, str) else True)
        if not ok:
            kind = {bool: "on or off", int: "a whole number", float: "a number", str: "text"}[type(want)]
            raise ValueError(f"“{k.replace('_', ' ')}” must be {kind}.")
    merged = {**get(db, key), **value}
    row = db.get(Setting, key)
    if row:
        row.value = merged
    else:
        db.add(Setting(key=key, value=merged))
    return merged


def all_settings(db: Session) -> dict:
    return {k: get(db, k) for k in DEFAULTS}
