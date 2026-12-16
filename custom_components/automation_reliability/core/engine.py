import inspect
from typing import Any, Callable

from .checks.critical_feedback import check_critical_without_feedback
from .checks.wait_timeout import check_wait_without_timeout
from .models import AnalysisContext, Finding, Rule, normalize_label
from .normalizer import normalize_automation

CheckFn = Callable[..., list[Finding]]

# Register kontrolnych funkcii pre jednotlive typy pravidiel (Mapa)
check_registry: dict[str, CheckFn] = {
    "wait_without_timeout": check_wait_without_timeout,
    "critical_without_feedback": check_critical_without_feedback,
}


def register_check(check_type: str, check_fn: CheckFn) -> None:
    # Umoznuje jednoducho pridavat nove pravidla do systemu v buducnosti
    check_registry[check_type] = check_fn


def _is_rule_suppressed(labels: set[str], rule_id: str) -> bool:
    rule_label = f"ignore_{normalize_label(rule_id)}"
    return rule_label in labels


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
    # Zjednotime vstup na zoznam, ci uz pride jedna automatizacia alebo viacero
    if isinstance(automations, dict):
        automations_list = [automations]
    else:
        automations_list = list(automations)

    collected_findings: list[Finding] = []

    for raw_automation in automations_list:
        if not isinstance(raw_automation, dict):
            continue

        # Automatizaciu najprv znormalizujeme (zjednotime syntax)
        normalized_automation = normalize_automation(raw_automation)
        raw_id = normalized_automation.get("id")
        automation_id = str(raw_id) if raw_id not in (None, "") else None

        labels = (
            context.automation_labels.get(automation_id, set())
            if context is not None and automation_id is not None
            else set()
        )
        # Automatizaciu so stitkom na potlacenie preskocime celu
        if context is not None and context.ignore_label in labels:
            continue

        # Prejdeme vsetky pravidla z katalogu
        for rule in rules:
            # Vypnute pravidla alebo pravidla potlacene stitkom preskocime
            if not rule.enabled or _is_rule_suppressed(labels, rule.id):
                continue

            # Najdeme prislusnu kontrolnu funkciu pre dane pravidlo
            check_function = check_registry.get(rule.check_type)
            if check_function is None:
                continue

            # Spustime kontrolu a pridame zistene nalezy
            rule_findings = _run_check(check_function, normalized_automation, rule, context)
            for finding in rule_findings:
                if finding.automation_id is None:
                    finding.automation_id = automation_id
            collected_findings.extend(rule_findings)

    return collected_findings
