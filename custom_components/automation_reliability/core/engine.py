import inspect
from typing import Any, Callable

from .checks.critical_feedback import check_critical_without_feedback
from .checks.wait_timeout import check_wait_without_timeout
from .models import AnalysisContext, Finding, Rule, normalize_label
from .normalizer import normalize_automation

CheckFn = Callable[..., list[Finding]]

# Register kontrolnych funkcii pre jednotlive typy pravidiel
check_registry: dict[str, CheckFn] = {
    "wait_without_timeout": check_wait_without_timeout,
    "critical_without_feedback": check_critical_without_feedback,
}


def _is_rule_suppressed(labels: set[str], rule_id: str) -> bool:
    return f"ignore_{normalize_label(rule_id)}" in labels


def _run_check(
    check_function: CheckFn,
    automation: dict[str, Any],
    rule: Rule,
    context: AnalysisContext | None,
) -> list[Finding]:
    # Starsi typ kontrol berie 2 parametre, kontextove pravidla beru 3
    if len(inspect.signature(check_function).parameters) >= 3:
        return check_function(automation, rule, context)
    return check_function(automation, rule)


def analyze(
    automations: list[dict[str, Any]] | dict[str, Any],
    rules: list[Rule],
    context: AnalysisContext | None = None,
) -> list[Finding]:
    automations_list = [automations] if isinstance(automations, dict) else list(automations)
    collected_findings: list[Finding] = []

    for raw_automation in automations_list:
        if not isinstance(raw_automation, dict):
            continue

        normalized = normalize_automation(raw_automation)
        raw_id = normalized.get("id")
        automation_id = str(raw_id) if raw_id not in (None, "") else None

        labels: set[str] = set()
        if context is not None and automation_id is not None:
            labels = context.automation_labels.get(automation_id, set())
            if context.ignore_label in labels:
                continue

        for rule in rules:
            if not rule.enabled or (labels and _is_rule_suppressed(labels, rule.id)):
                continue

            check_function = check_registry.get(rule.check_type)
            if check_function is None:
                continue

            rule_findings = _run_check(check_function, normalized, rule, context)
            for finding in rule_findings:
                finding.automation_id = automation_id
            collected_findings.extend(rule_findings)

    return collected_findings
