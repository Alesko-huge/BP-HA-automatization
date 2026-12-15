from typing import Any

from ..helpers import (
    get_automation_alias,
    get_automation_mode,
    is_template,
    iter_actions,
    parse_duration_seconds,
)
from ..models import Finding, Rule


def _has_valid_timeout(action: dict[str, Any]) -> bool:
    if "timeout" not in action or action["timeout"] is None:
        return False

    timeout = action["timeout"]
    if is_template(timeout):
        return True

    if isinstance(timeout, str) and not timeout.strip():
        return False

    seconds = parse_duration_seconds(timeout)
    if seconds is not None and seconds <= 0:
        return False

    return True


def check_wait_without_timeout(
    automation: dict[str, Any],
    rule: Rule,
) -> list[Finding]:
    actions = automation.get("actions", [])
    if not isinstance(actions, list):
        return []

    automation_alias = get_automation_alias(automation)
    mode = get_automation_mode(automation)
    # V rezime single hrozi trvale zablokovanie, mimo single ide len o varovanie
    severity = (
        rule.severity
        if mode == "single"
        else str(rule.params.get("non_single_severity", rule.severity))
    )

    findings: list[Finding] = []
    for action_path, action in iter_actions(actions, "actions"):
        for wait_key in ("wait_for_trigger", "wait_template"):
            if wait_key in action and not _has_valid_timeout(action):
                findings.append(
                    Finding(
                        rule_id=rule.id,
                        automation_alias=automation_alias,
                        path=f"{action_path}.{wait_key}",
                        severity=severity,
                        message=rule.message,
                    )
                )

    return findings
