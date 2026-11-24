from typing import Any, Callable

from .checks.wait_timeout import check_wait_without_timeout
from .models import Finding, Rule
from .normalizer import normalize_automation

# Register kontrolnych funkcii pre jednotlive typy pravidiel (Mapa)
check_registry: dict[str, Callable[[dict[str, Any], Rule], list[Finding]]] = {
    "wait_without_timeout": check_wait_without_timeout,
}


def register_check(
    check_type: str,
    check_fn: Callable[[dict[str, Any], Rule], list[Finding]],
) -> None:
    # Umoznuje jednoducho pridavat nove pravidla do systemu v buducnosti
    check_registry[check_type] = check_fn


def analyze(
    automations: list[dict[str, Any]] | dict[str, Any],
    rules: list[Rule],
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

        # Prejdeme vsetky pravidla z katalogu
        for rule in rules:
            # Vypnute pravidla preskocime
            if not rule.enabled:
                continue

            # Najdeme prislusnu kontrolnu funkciu pre dane pravidlo
            check_function = check_registry.get(rule.check_type)
            if check_function is None:
                continue

            # Spustime kontrolu a pridame zistene nalezy
            rule_findings = check_function(normalized_automation, rule)
            for finding in rule_findings:
                if finding.automation_id is None:
                    finding.automation_id = automation_id
            collected_findings.extend(rule_findings)

    return collected_findings
