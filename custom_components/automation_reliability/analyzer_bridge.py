from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers.issue_registry import IssueSeverity
from homeassistant.util import slugify

from .core.catalog import load_rules
from .core.engine import analyze
from .core.models import AnalysisContext, EntityInfo, Finding, Rule
from .const import DOMAIN

logger = logging.getLogger(__name__)

ANALYSIS_ERROR_ISSUE_ID = "analysis_failed"


class AnalysisLoadError(Exception):
    # Chyba pri citani pravidiel alebo konfiguracie automatizacii
    pass


def get_rules_path(hass: HomeAssistant) -> Path:
    # Hladame priamo v priecinku integracie: custom_components/automation_reliability/rules.yaml
    local_path = Path(__file__).parent / "rules.yaml"
    if local_path.is_file():
        return local_path

    # Fallback na konfiguracny priecinok HA: <config>/rules.yaml
    config_path = Path(hass.config.path("rules.yaml"))
    if config_path.is_file():
        return config_path

    return local_path


def load_rules_file(rules_path: Path) -> list[Rule]:
    # Synchronne nacitanie pravidiel zo suboru
    if not rules_path.is_file():
        raise AnalysisLoadError(f"Subor s pravidlami nebol najdeny na ceste {rules_path}")
    try:
        return load_rules(rules_path)
    except Exception as err:
        raise AnalysisLoadError(
            f"Chyba pri nacitani pravidiel zo suboru {rules_path}: {err}"
        ) from err


def load_automations_file(file_path: str) -> list[dict[str, Any]]:
    # Synchronne nacitanie automations.yaml cez HA YAML loader
    path = Path(file_path)
    if not path.is_file():
        raise AnalysisLoadError(f"Subor s automatizaciami {file_path} neexistuje")

    try:
        from homeassistant.util.yaml import load_yaml

        data = load_yaml(file_path)
    except Exception as err:
        raise AnalysisLoadError(
            f"Nepodarilo sa precitat automatizacie z {file_path}: {err}"
        ) from err

    if data is None:
        return []
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        return [data]
    raise AnalysisLoadError(
        f"Neocakavany format dat v {file_path}: {type(data).__name__}"
    )


def _resolve_labels(raw_labels: Any, label_names: dict[str, str]) -> set[str]:
    resolved: set[str] = set()
    for label_id in raw_labels or ():
        text_id = str(label_id).strip()
        if not text_id:
            continue
        resolved.add(text_id)
        label_name = label_names.get(text_id, "").strip()
        if label_name:
            resolved.add(label_name)
    return resolved


def build_analysis_context(hass: HomeAssistant) -> AnalysisContext:
    # Nacitame registre HA do cisteho Python kontextu pre analyticke jadro
    entity_reg = er.async_get(hass)
    device_reg = dr.async_get(hass)
    label_reg = lr.async_get(hass)

    label_names = {
        entry.label_id: entry.name
        for entry in label_reg.async_list_labels()
        if entry.name
    }

    entities: dict[str, EntityInfo] = {}
    automation_labels: dict[str, set[str]] = {}

    for entry in entity_reg.entities.values():
        combined_labels = set(entry.labels or ())
        if entry.device_id:
            device = device_reg.async_get(entry.device_id)
            if device and device.labels:
                combined_labels.update(device.labels)

        resolved_labels = _resolve_labels(combined_labels, label_names)

        if entry.platform == "automation" and entry.unique_id and resolved_labels:
            automation_labels[str(entry.unique_id)] = resolved_labels

        state = hass.states.get(entry.entity_id)
        state_device_class = state.attributes.get("device_class") if state else None
        device_class = entry.device_class or entry.original_device_class or state_device_class

        entities[entry.entity_id] = EntityInfo(
            entity_id=entry.entity_id,
            platform=entry.platform or "",
            device_id=entry.device_id,
            device_class=str(device_class) if device_class else None,
            labels=resolved_labels,
        )

    # Doplnime entity, ktore su iba v runtime stavoch (napr. ciste YAML pomocniky)
    for state in hass.states.async_all():
        if state.entity_id not in entities:
            device_class = state.attributes.get("device_class")
            entities[state.entity_id] = EntityInfo(
                entity_id=state.entity_id,
                device_class=str(device_class) if device_class else None,
            )

    return AnalysisContext(
        entities=entities,
        automation_labels=automation_labels,
    )


async def async_run_analysis(hass: HomeAssistant) -> list[Finding]:
    # Neblokujuce spustenie analyzy cez executor
    rules_path = get_rules_path(hass)
    automations_path = hass.config.path("automations.yaml")

    rules = await hass.async_add_executor_job(load_rules_file, rules_path)
    automations = await hass.async_add_executor_job(load_automations_file, automations_path)
    context = build_analysis_context(hass)

    findings: list[Finding] = await hass.async_add_executor_job(
        analyze, automations, rules, context
    )
    return findings


def _build_issue_id(finding: Finding, used_ids: set[str]) -> str:
    auto_key = finding.automation_id or finding.automation_alias
    auto_slug = slugify(auto_key) or "unknown_automation"
    path_slug = slugify(finding.path) or "unknown_path"
    base_id = f"{finding.rule_id}_{auto_slug}_{path_slug}"
    candidate = base_id
    suffix = 2
    while candidate in used_ids:
        candidate = f"{base_id}_{suffix}"
        suffix += 1
    return candidate


def async_report_analysis_error(hass: HomeAssistant, reason: str) -> None:
    # Pri chybe nacitania ponechame povodne nalezy a nahlasime zlyhanie analyzy do Repairs
    ir.async_create_issue(
        hass=hass,
        domain=DOMAIN,
        issue_id=ANALYSIS_ERROR_ISSUE_ID,
        is_fixable=False,
        is_persistent=False,
        severity=IssueSeverity.ERROR,
        translation_key="analysis_failed",
        translation_placeholders={"reason": reason},
    )


def async_sync_repairs(hass: HomeAssistant, findings: list[Finding]) -> None:
    # Synchronizacia zistenych chyb do Home Assistant Repairs
    ir.async_delete_issue(hass, DOMAIN, ANALYSIS_ERROR_ISSUE_ID)
    domain_data = hass.data.setdefault(DOMAIN, {})
    issue_registry = ir.async_get(hass)
    registry_issues: set[str] = {
        issue_id
        for domain, issue_id in list(issue_registry.issues)
        if domain == DOMAIN and issue_id != ANALYSIS_ERROR_ISSUE_ID
    }
    previous_issues: set[str] = (
        domain_data.setdefault("active_issues", set()) | registry_issues
    )

    current_issues: set[str] = set()

    for finding in findings:
        issue_id = _build_issue_id(finding, current_issues)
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

    # Automaticke vymazanie chyb, ktore uz pouzivatel opravil alebo odstranil
    for old_issue_id in previous_issues - current_issues:
        ir.async_delete_issue(hass, DOMAIN, old_issue_id)

    domain_data["active_issues"] = current_issues
