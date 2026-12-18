from pathlib import Path
from typing import Any
import yaml

from .models import FindingMessage, Rule


def load_rules(
    rules_path: str | Path | None = None,
    include_disabled: bool = False,
) -> list[Rule]:
    target_path = (
        Path(__file__).parent.parent / "rules.yaml"
        if rules_path is None
        else Path(rules_path)
    )

    with open(target_path, "r", encoding="utf-8") as file_stream:
        yaml_content = yaml.safe_load(file_stream) or {}

    if isinstance(yaml_content, list):
        rules_entries = yaml_content
    elif isinstance(yaml_content, dict):
        rules_entries = yaml_content.get("rules", [])
    else:
        rules_entries = []

    loaded_rules: list[Rule] = []
    for rule_entry in rules_entries:
        if not isinstance(rule_entry, dict):
            continue

        enabled = bool(rule_entry.get("enabled", True))
        if not include_disabled and not enabled:
            continue

        raw_layer = rule_entry.get("layer")
        layer = (
            int(raw_layer)
            if isinstance(raw_layer, int) and not isinstance(raw_layer, bool)
            else None
        )

        raw_refs = rule_entry.get("incident_refs")
        if isinstance(raw_refs, list):
            incident_refs = [str(ref) for ref in raw_refs]
        elif isinstance(raw_refs, str):
            incident_refs = [raw_refs]
        else:
            incident_refs = []

        raw_params = rule_entry.get("params")
        params = dict(raw_params) if isinstance(raw_params, dict) else {}

        message_data = rule_entry.get("message") or {}
        if isinstance(message_data, dict):
            message = FindingMessage(
                what=str(message_data.get("what", "")),
                why=str(message_data.get("why", "")),
                how=str(message_data.get("how", "")),
            )
        else:
            message = FindingMessage(what=str(message_data))

        loaded_rules.append(
            Rule(
                id=str(rule_entry.get("id", "")),
                check_type=str(rule_entry.get("check_type", "")),
                severity=str(rule_entry.get("severity", "error")),
                enabled=enabled,
                name=str(rule_entry.get("name", "")),
                layer=layer,
                incident_refs=incident_refs,
                params=params,
                message=message,
            )
        )

    return loaded_rules
