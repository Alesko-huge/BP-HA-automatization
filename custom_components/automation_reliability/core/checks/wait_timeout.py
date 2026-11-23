from typing import Any
from ..models import Finding, Rule


def traverse_actions(
    actions: list[Any],
    path_prefix: str,
    automation_alias: str,
    rule: Rule,
) -> list[Finding]:
    findings: list[Finding] = []

    for action_index, action in enumerate(actions):
        if not isinstance(action, dict):
            continue

        current_path = f"{path_prefix}[{action_index}]"

        # Kontrola pre wait_for_trigger
        if "wait_for_trigger" in action:
            if "timeout" not in action or action["timeout"] is None:
                findings.append(
                    Finding(
                        rule_id=rule.id,
                        automation_alias=automation_alias,
                        path=f"{current_path}.wait_for_trigger",
                        severity=rule.severity,
                        message=rule.message,
                    )
                )

        # Kontrola pre wait_template
        if "wait_template" in action:
            if "timeout" not in action or action["timeout"] is None:
                findings.append(
                    Finding(
                        rule_id=rule.id,
                        automation_alias=automation_alias,
                        path=f"{current_path}.wait_template",
                        severity=rule.severity,
                        message=rule.message,
                    )
                )

        # Rekurzivne prechadzanie vnorenych vetiev v 'choose'
        if "choose" in action:
            choose_data = action["choose"]
            if isinstance(choose_data, list):
                for choice_index, choice_item in enumerate(choose_data):
                    if isinstance(choice_item, dict) and "sequence" in choice_item:
                        sequence_raw = choice_item["sequence"]
                        sequence_items = sequence_raw if isinstance(sequence_raw, list) else [sequence_raw]
                        findings.extend(
                            traverse_actions(
                                sequence_items,
                                f"{current_path}.choose[{choice_index}].sequence",
                                automation_alias,
                                rule,
                            )
                        )
            elif isinstance(choose_data, dict) and "sequence" in choose_data:
                sequence_raw = choose_data["sequence"]
                sequence_items = sequence_raw if isinstance(sequence_raw, list) else [sequence_raw]
                findings.extend(
                    traverse_actions(
                        sequence_items,
                        f"{current_path}.choose.sequence",
                        automation_alias,
                        rule,
                    )
                )

        # Rekurzivne prechadzanie vetvy 'default' v 'choose'
        if "default" in action:
            default_data = action["default"]
            default_items = default_data if isinstance(default_data, list) else [default_data]
            findings.extend(
                traverse_actions(
                    default_items,
                    f"{current_path}.default",
                    automation_alias,
                    rule,
                )
            )

        # Rekurzivne prechadzanie 'then' a 'else' vetiev v 'if'
        if "then" in action:
            then_data = action["then"]
            then_items = then_data if isinstance(then_data, list) else [then_data]
            findings.extend(
                traverse_actions(
                    then_items,
                    f"{current_path}.then",
                    automation_alias,
                    rule,
                )
            )
        if "else" in action:
            else_data = action["else"]
            else_items = else_data if isinstance(else_data, list) else [else_data]
            findings.extend(
                traverse_actions(
                    else_items,
                    f"{current_path}.else",
                    automation_alias,
                    rule,
                )
            )

        # Rekurzivne prechadzanie cyklu 'repeat'
        if "repeat" in action and isinstance(action["repeat"], dict):
            repeat_data = action["repeat"]
            if "sequence" in repeat_data:
                sequence_raw = repeat_data["sequence"]
                sequence_items = sequence_raw if isinstance(sequence_raw, list) else [sequence_raw]
                findings.extend(
                    traverse_actions(
                        sequence_items,
                        f"{current_path}.repeat.sequence",
                        automation_alias,
                        rule,
                    )
                )

        # Rekurzivne prechadzanie bloku 'sequence'
        if "sequence" in action:
            sequence_data = action["sequence"]
            sequence_items = sequence_data if isinstance(sequence_data, list) else [sequence_data]
            findings.extend(
                traverse_actions(
                    sequence_items,
                    f"{current_path}.sequence",
                    automation_alias,
                    rule,
                )
            )

        # Rekurzivne prechadzanie paralelnych vetiev parallel
        # HA pritom v YAML podporuje dva rozne formaty zapisu vetiev
        if "parallel" in action:
            parallel_data = action["parallel"]
            if isinstance(parallel_data, list):
                for parallel_index, parallel_item in enumerate(parallel_data):
                    #  Vetva je zabalena v kluci sequence
                    if isinstance(parallel_item, dict) and "sequence" in parallel_item:
                        sequence_raw = parallel_item["sequence"]
                        sequence_items = sequence_raw if isinstance(sequence_raw, list) else [sequence_raw]
                        findings.extend(
                            traverse_actions(
                                sequence_items,
                                f"{current_path}.parallel[{parallel_index}].sequence",
                                automation_alias,
                                rule,
                            )
                        )
                    # Kompaktny zapis, kde vetva je priamo samotna akcia
                    elif isinstance(parallel_item, dict):
                        findings.extend(
                            traverse_actions(
                                [parallel_item],
                                f"{current_path}.parallel[{parallel_index}]",
                                automation_alias,
                                rule,
                            )
                        )

    return findings


def check_wait_without_timeout(
    automation: dict[str, Any],
    rule: Rule,
) -> list[Finding]:
    automation_alias = str(automation.get("alias") or automation.get("id") or "unnamed_automation")
    actions = automation.get("actions", [])
    if not isinstance(actions, list):
        return []

    return traverse_actions(actions, "actions", automation_alias, rule)
