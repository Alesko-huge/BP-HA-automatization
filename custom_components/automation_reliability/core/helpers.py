from collections.abc import Iterator
from typing import Any


def is_template(value: Any) -> bool:
    # Sablony {{ ... }} / {% ... %} nevieme staticky vyhodnotit
    return isinstance(value, str) and ("{{" in value or "{%" in value)


def get_automation_alias(automation: dict[str, Any]) -> str:
    return str(automation.get("alias") or automation.get("id") or "unnamed_automation")


def get_automation_mode(automation: dict[str, Any]) -> str:
    # Ak v YAML chyba mode, HA automatizacia pouziva predvolene single
    raw_mode = automation.get("mode")
    if isinstance(raw_mode, str) and raw_mode.strip():
        return raw_mode.strip().lower()
    return "single"


def _to_number(value: Any) -> float | None:
    # Prevod ciselnej hodnoty, True/False a sablony preskocime
    if isinstance(value, bool) or is_template(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None
    return None


def parse_duration_seconds(value: Any) -> float | None:
    # Zapis cez slovnik, napr. {'hours': 1, 'minutes': 30}
    if isinstance(value, dict):
        units = {
            "days": 86400.0,
            "hours": 3600.0,
            "minutes": 60.0,
            "seconds": 1.0,
            "milliseconds": 0.001,
        }
        total = 0.0
        has_unit = False
        for key, factor in units.items():
            if value.get(key) is None:
                continue
            part = _to_number(value[key])
            if part is None:
                return None
            total += part * factor
            has_unit = True
        return total if has_unit else None

    # Zapis s dvojbodkou - v HA znamena HH:MM alebo HH:MM:SS
    if isinstance(value, str) and ":" in value:
        parts = value.strip().split(":")
        if len(parts) not in (2, 3):
            return None
        hours = _to_number(parts[0])
        minutes = _to_number(parts[1])
        seconds = _to_number(parts[2]) if len(parts) == 3 else 0.0
        if hours is None or minutes is None or seconds is None:
            return None
        return hours * 3600.0 + minutes * 60.0 + seconds

    # Samostatna hodnota v sekundach (cislo alebo string)
    return _to_number(value)


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [value]


def iter_action_sequences(
    actions: list[Any],
    path_prefix: str = "actions",
) -> Iterator[tuple[str, list[Any]]]:
    # Najprv vratime aktualnu sekvenciu, potom rekurzivne jej vnorene vetvy
    yield path_prefix, actions

    for index, action in enumerate(actions):
        if not isinstance(action, dict):
            continue

        current_path = f"{path_prefix}[{index}]"

        if "choose" in action:
            choose_data = action["choose"]
            if isinstance(choose_data, list):
                for choice_idx, choice_item in enumerate(choose_data):
                    if isinstance(choice_item, dict) and "sequence" in choice_item:
                        yield from iter_action_sequences(
                            _as_list(choice_item["sequence"]),
                            f"{current_path}.choose[{choice_idx}].sequence",
                        )
            elif isinstance(choose_data, dict) and "sequence" in choose_data:
                yield from iter_action_sequences(
                    _as_list(choose_data["sequence"]),
                    f"{current_path}.choose.sequence",
                )

        for key in ("default", "then", "else", "sequence"):
            if key in action:
                yield from iter_action_sequences(
                    _as_list(action[key]),
                    f"{current_path}.{key}",
                )

        repeat_data = action.get("repeat")
        if isinstance(repeat_data, dict) and "sequence" in repeat_data:
            yield from iter_action_sequences(
                _as_list(repeat_data["sequence"]),
                f"{current_path}.repeat.sequence",
            )

        parallel_data = action.get("parallel")
        if isinstance(parallel_data, list):
            for parallel_idx, parallel_item in enumerate(parallel_data):
                if isinstance(parallel_item, dict) and "sequence" in parallel_item:
                    yield from iter_action_sequences(
                        _as_list(parallel_item["sequence"]),
                        f"{current_path}.parallel[{parallel_idx}].sequence",
                    )
                elif isinstance(parallel_item, dict):
                    # Kompaktny zapis parallel bez vnoreneho kluca sequence
                    yield from iter_action_sequences(
                        [parallel_item],
                        f"{current_path}.parallel[{parallel_idx}]",
                    )


def iter_actions(
    actions: list[Any],
    path_prefix: str = "actions",
) -> Iterator[tuple[str, dict[str, Any]]]:
    # Postupne vrati kazdu jednotlivu akciu aj s jej cestou
    for seq_path, sequence in iter_action_sequences(actions, path_prefix):
        for index, action in enumerate(sequence):
            if isinstance(action, dict):
                yield f"{seq_path}[{index}]", action
