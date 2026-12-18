from copy import deepcopy
from typing import Any


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return list(value) if isinstance(value, list) else [value]


def _normalize_trigger(step: Any) -> Any:
    if not isinstance(step, dict):
        return step

    # Zjednotenie stareho (platform:) a noveho (trigger:) zapisu spustaca
    if "platform" in step and "trigger" not in step:
        step["trigger"] = step["platform"]
    elif "trigger" in step and "platform" not in step and isinstance(step["trigger"], str):
        step["platform"] = step["trigger"]
    return step


def _normalize_steps(raw: Any) -> list[Any]:
    return [_normalize_action(step) for step in _as_list(raw)]


def _normalize_action(step: Any) -> Any:
    if not isinstance(step, dict):
        return step

    # Zjednotenie stareho (service:) a noveho (action:) volania sluzieb
    if "service" in step and "action" not in step:
        step["action"] = step["service"]
    elif "action" in step and "service" not in step and isinstance(step["action"], str):
        step["service"] = step["action"]

    if "wait_for_trigger" in step:
        step["wait_for_trigger"] = [
            _normalize_trigger(item) for item in _as_list(step["wait_for_trigger"])
        ]

    if "choose" in step:
        choose_data = step["choose"]
        if isinstance(choose_data, list):
            for choice in choose_data:
                if isinstance(choice, dict) and "sequence" in choice:
                    choice["sequence"] = _normalize_steps(choice["sequence"])
        elif isinstance(choose_data, dict) and "sequence" in choose_data:
            choose_data["sequence"] = _normalize_steps(choose_data["sequence"])

    for key in ("default", "then", "else", "sequence"):
        if key in step:
            step[key] = _normalize_steps(step[key])

    repeat_data = step.get("repeat")
    if isinstance(repeat_data, dict) and "sequence" in repeat_data:
        repeat_data["sequence"] = _normalize_steps(repeat_data["sequence"])

    parallel_data = step.get("parallel")
    if isinstance(parallel_data, list):
        normalized_parallel = []
        for item in parallel_data:
            if isinstance(item, dict) and "sequence" in item:
                item["sequence"] = _normalize_steps(item["sequence"])
                normalized_parallel.append(item)
            else:
                normalized_parallel.append(_normalize_action(item))
        step["parallel"] = normalized_parallel

    return step


def _extract_section(data: dict[str, Any], plural_key: str, singular_key: str) -> list[Any]:
    if plural_key in data:
        return _as_list(data[plural_key])
    if singular_key in data:
        return _as_list(data[singular_key])
    return []


def normalize_automation(automation: dict[str, Any]) -> dict[str, Any]:
    # Pracujeme s hlbokou kopiou, aby sme nezmenili povodne nacitane data
    normalized = deepcopy(automation)

    triggers = [_normalize_trigger(step) for step in _extract_section(normalized, "triggers", "trigger")]
    normalized["triggers"] = triggers
    normalized["trigger"] = triggers

    conditions = _extract_section(normalized, "conditions", "condition")
    normalized["conditions"] = conditions
    normalized["condition"] = conditions

    actions = [_normalize_action(step) for step in _extract_section(normalized, "actions", "action")]
    normalized["actions"] = actions
    normalized["action"] = actions

    return normalized
