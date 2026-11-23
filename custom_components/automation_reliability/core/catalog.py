from pathlib import Path
from typing import Any
import yaml

from .models import FindingMessage, Rule


def load_rules(
    rules_path: str | Path | None = None,
    include_disabled: bool = False,
) -> list[Rule]:
    # Ak cesta nie je zadana, pouzijeme predvolenu cestu k rules.yaml vedla core
    if rules_path is None:
        target_path = Path(__file__).parent.parent / "rules.yaml"
    else:
        target_path = Path(rules_path)

    # Overenie existencie suboru s pravidlami
    if not target_path.exists():
        raise FileNotFoundError(f"Katalog pravidiel nebol najdeny na ceste: {target_path}")

    # Nacitanie obsahu YAML suboru
    with open(target_path, "r", encoding="utf-8") as file_stream:
        yaml_content = yaml.safe_load(file_stream) or {}

    # Podpora pre format zoznamu aj slovnika s klucom 'rules'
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

        rule_id = str(rule_entry.get("id", ""))
        check_type = str(rule_entry.get("check_type", ""))
        severity = str(rule_entry.get("severity", "error"))
        enabled = bool(rule_entry.get("enabled", True))
        name = str(rule_entry.get("name", ""))

        # Nacitanie strukturovanej spravy (what, why, how)
        message_data = rule_entry.get("message") or rule_entry.get("description") or {}
        if isinstance(message_data, dict):
            message = FindingMessage(
                what=str(message_data.get("what", "")),
                why=str(message_data.get("why", "")),
                how=str(message_data.get("how", "")),
            )
        else:
            message = FindingMessage(what=str(message_data), why="", how="")

        rule = Rule(
            id=rule_id,
            check_type=check_type,
            severity=severity,
            enabled=enabled,
            name=name,
            message=message,
        )

        # Ak je pravidlo vypnute a neziadame aj vypnute, preskocime ho
        if not include_disabled and not rule.enabled:
            continue

        loaded_rules.append(rule)

    return loaded_rules
