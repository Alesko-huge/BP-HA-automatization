from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.issue_registry import IssueSeverity
from homeassistant.util import slugify

try:
    from .core.catalog import load_rules
    from .core.engine import analyze
    from .core.models import Finding, Rule
except ImportError:
    from core.catalog import load_rules
    from core.engine import analyze
    from core.models import Finding, Rule

from .const import DOMAIN

logger = logging.getLogger(__name__)


def get_rules_path(hass: HomeAssistant) -> Path:
    # Hladame najprv v priecinku integracie: custom_components/automation_reliability/rules/rules.yaml
    local_path = Path(__file__).parent / "rules" / "rules.yaml"
    if local_path.is_file():
        return local_path

    # V konfiguracnom priecinku HA: <config>/rules/rules.yaml
    config_path = Path(hass.config.path("rules/rules.yaml"))
    if config_path.is_file():
        return config_path

    # Fallback na koren repozitara (pre vyvojarske prostredie)
    repo_path = Path("rules/rules.yaml")
    if repo_path.is_file():
        return repo_path.resolve()

    return local_path


def load_rules_file(rules_path: Path) -> list[Rule]:
    # Synchronne nacitanie pravidiel zo suboru
    if not rules_path.is_file():
        logger.warning("Subor s pravidlami nebol najdeny na ceste %s", rules_path)
        return []
    try:
        return load_rules(rules_path)
    except Exception as err:
        logger.warning("Chyba pri nacitani pravidiel zo suboru %s: %s", rules_path, err)
        return []


def load_automations_file(file_path: str) -> list[dict[str, Any]]:
    # Synchronne nacitanie automations.yaml cez HA YAML loader
    path = Path(file_path)
    if not path.is_file():
        logger.debug("Subor s automatizaciami %s neexistuje", file_path)
        return []

    try:
        from homeassistant.util.yaml import load_yaml

        data = load_yaml(file_path)
    except Exception as err:
        logger.warning("Nepodarilo sa precitat automatizacie z %s: %s", file_path, err)
        return []

    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        return [data]
    return []


async def async_run_analysis(hass: HomeAssistant) -> list[Finding]:
    # Neblokujuce spustenie analyzy cez executor
    rules_path = get_rules_path(hass)
    automations_path = hass.config.path("automations.yaml")

    rules = await hass.async_add_executor_job(load_rules_file, rules_path)
    automations = await hass.async_add_executor_job(load_automations_file, automations_path)

    findings: list[Finding] = await hass.async_add_executor_job(
        analyze, automations, rules
    )
    return findings


def async_sync_repairs(hass: HomeAssistant, findings: list[Finding]) -> None:
    # Synchronizacia zistenych chyb do Home Assistant Repairs
    domain_data = hass.data.setdefault(DOMAIN, {})
    previous_issues: set[str] = domain_data.setdefault("active_issues", set())

    current_issues: set[str] = set()

    for finding in findings:
        alias_slug = slugify(finding.automation_alias) or "unknown_automation"
        path_slug = slugify(finding.path) or "unknown_path"
        issue_id = f"{finding.rule_id}_{alias_slug}_{path_slug}"
        current_issues.add(issue_id)

        severity = (
            IssueSeverity.ERROR
            if finding.severity.lower() == "error"
            else IssueSeverity.WARNING
        )

        ir.async_create_issue(
            hass=hass,
            domain=DOMAIN,
            issue_id=issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=severity,
            translation_key="reliability_finding",
            translation_placeholders={
                "rule_id": finding.rule_id,
                "automation": finding.automation_alias,
                "path": finding.path,
                "what": finding.message.what,
                "why": finding.message.why,
                "how": finding.message.how,
            },
        )

    # Automaticke vymazanie chyb, ktore uz pouzivatel opravil
    for old_issue_id in previous_issues - current_issues:
        ir.async_delete_issue(hass, DOMAIN, old_issue_id)

    domain_data["active_issues"] = current_issues
