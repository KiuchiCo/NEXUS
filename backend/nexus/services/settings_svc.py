from copy import deepcopy

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..models import Setting

AGENT_EXECUTION_LOCK_KEY = 20_818_249_015_740_739

DEFAULTS: dict[str, dict] = {
    "general": {"workspace_name": "NEXUS", "owner_name": ""},
    "retrieval": {"limit": 8, "min_similarity": 0.5, "similarity_window": 0.12, "graph_depth": 1, "max_context_chars": 12000},
    "memory": {"auto_episodic": True, "auto_extract": True, "agent_writes_require_approval": True,
               "duplicate_threshold": 0.92, "related_threshold": 0.8, "stale_days": 180},
    "routing": {"default_provider_id": None, "easy_model": None, "standard_model": None,
                "fast_model": None, "complex_model": None,
                "complex_threshold_chars": 600, "max_output_tokens": 4096, "model_prices": {},
                "per_run_budget_usd": None, "per_task_budget_usd": None,
                "per_agent_daily_budget_usd": None, "global_daily_budget_usd": None,
                "global_monthly_budget_usd": None},
    "privacy": {"send_sensitive_to_external": False},
    "agents": {"max_delegation_depth": 2, "max_delegations_per_run": 4, "max_tool_calls_per_run": 12,
               "execution_stopped": False, "run_timeout_seconds": 900},
    "notifications": {"on_approval": True, "on_failure": True, "on_agent_complete": False, "on_deadline": True,
                      "on_workflow": True, "on_integration_error": True, "on_memory_review": True},
}


def lock_agent_execution(db: Session) -> None:
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": AGENT_EXECUTION_LOCK_KEY})


def get(db: Session, key: str) -> dict:
    row = db.get(Setting, key, populate_existing=key == "agents")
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
    if key == "agents":
        # Routine settings updates merge the current stop flag under the same lock
        # used by dispatch and stop/resume, even if this session previously read it.
        lock_agent_execution(db)
    current = get(db, key)
    merged = {**current, **value}
    if key == "routing":
        for name in ("per_run_budget_usd", "per_task_budget_usd", "per_agent_daily_budget_usd",
                     "global_daily_budget_usd", "global_monthly_budget_usd"):
            amount = merged.get(name)
            if amount is not None and (not isinstance(amount, (int, float)) or isinstance(amount, bool) or amount < 0):
                raise ValueError(f"“{name.replace('_', ' ')}” must be a non-negative number or blank.")
        cap = merged.get("max_output_tokens")
        if not isinstance(cap, int) or isinstance(cap, bool) or not 1 <= cap <= 200000:
            raise ValueError("“max output tokens” must be from 1 to 200000.")
        prices = merged.get("model_prices")
        if not isinstance(prices, dict):
            raise ValueError("“model prices” must be a JSON object.")
        for model_key, rates in prices.items():
            if not isinstance(model_key, str) or not isinstance(rates, dict):
                raise ValueError("Each model price must be an object keyed by providerId:model.")
            for rate in ("input_usd_per_million", "output_usd_per_million"):
                amount = rates.get(rate)
                if not isinstance(amount, (int, float)) or isinstance(amount, bool) or amount < 0:
                    raise ValueError(f"Each model price needs a non-negative {rate}.")
    if key == "agents":
        if value.get("execution_stopped") and not current.get("execution_stopped"):
            # Only dedicated stop/resume writes the stop flag. Retain the generation
            # across resume so approvals from before a stop cannot be dispatched later.
            merged["approval_stop_generation"] = current.get("approval_stop_generation", 0) + 1
        timeout = merged.get("run_timeout_seconds")
        if not isinstance(timeout, int) or isinstance(timeout, bool) or not 30 <= timeout <= 3600:
            raise ValueError("Run timeout must be from 30 to 3600 seconds.")
    row = db.get(Setting, key)
    if row:
        row.value = merged
    else:
        db.add(Setting(key=key, value=merged))
    return merged


def all_settings(db: Session) -> dict:
    return {k: get(db, k) for k in DEFAULTS}
