from typing import Any

from ..helpers import (
    get_automation_alias,
    get_automation_mode,
    is_template,
    iter_actions,
    parse_duration_seconds,
)
from ..models import Finding, FindingMessage, Rule


def _has_valid_timeout(action: dict[str, Any]) -> bool:
    timeout = action.get("timeout")
    if timeout is None:
        return False
    if is_template(timeout):
        return True
    seconds = parse_duration_seconds(timeout)
    return seconds is not None and seconds > 0


def _has_trigger_for(action: dict[str, Any]) -> bool:
    return any(
        isinstance(t, dict) and t.get("for") is not None
        for t in action["wait_for_trigger"]
    )


def check_wait_without_timeout(
    automation: dict[str, Any],
    rule: Rule,
) -> list[Finding]:
    automation_alias = get_automation_alias(automation)
    mode = get_automation_mode(automation)
    # V rezime single hrozi trvale zablokovanie, mimo single ide len o varovanie
    severity = (
        rule.severity
        if mode == "single"
        else str(rule.params.get("non_single_severity", rule.severity))
    )

    findings: list[Finding] = []
    for action_path, action in iter_actions(automation["actions"], "actions"):
        for wait_key in ("wait_for_trigger", "wait_template"):
            if wait_key in action and not _has_valid_timeout(action):
                what = f"{rule.message.what} (krok: {wait_key}, mode: {mode})"
                if wait_key == "wait_for_trigger" and _has_trigger_for(action):
                    how = (
                        f"{rule.message.how} Vnútorné 'for:' nenahrádza timeout – "
                        f"nastavte timeout dlhší než 'for:' v kroku {wait_key}."
                    )
                else:
                    how = f"{rule.message.how} (krok: {wait_key})"
                findings.append(
                    Finding(
                        rule_id=rule.id,
                        automation_alias=automation_alias,
                        path=f"{action_path}.{wait_key}",
                        severity=severity,
                        message=FindingMessage(
                            what=what,
                            why=rule.message.why,
                            how=how,
                        ),
                    )
                )

    return findings
