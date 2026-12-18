from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError

from .analyzer_bridge import (
    AnalysisLoadError,
    async_report_analysis_error,
    async_run_analysis,
    async_sync_repairs,
)
from .const import DOMAIN

logger = logging.getLogger(__name__)

SERVICE_ANALYZE = "analyze"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    logger.info("Automation Reliability Analyzer bol uspesne nacitany")

    domain_data = hass.data.setdefault(DOMAIN, {})
    listeners: list[Any] = domain_data.setdefault("listeners", [])

    async def run_analysis_and_sync(raise_on_error: bool = False) -> list[Any]:
        try:
            findings = await async_run_analysis(hass)
            async_sync_repairs(hass, findings)
            logger.info("Analyza spolahlivosti dokoncena: najdenych %d chyb", len(findings))
            return findings
        except AnalysisLoadError as err:
            logger.error("Analyza spolahlivosti zlyhala: %s", err)
            async_report_analysis_error(hass, str(err))
            if raise_on_error:
                raise HomeAssistantError(str(err)) from err
            return []
        except Exception as err:
            logger.exception("Chyba pocas behu analyzy automatizacii: %s", err)
            async_report_analysis_error(hass, str(err))
            if raise_on_error:
                raise HomeAssistantError(str(err)) from err
            return []

    async def handle_analyze(call: ServiceCall) -> ServiceResponse:
        # Obsluha volania sluzby automation_reliability.analyze
        findings = await run_analysis_and_sync(raise_on_error=True)
        return {
            "count": len(findings),
            "findings": [
                {
                    "rule_id": finding.rule_id,
                    "automation": finding.automation_alias,
                    "path": finding.path,
                    "severity": finding.severity,
                    "message": dict(finding.message),
                }
                for finding in findings
            ],
        }

    # Registracia sluzby/akcie analyze s volitelnou odpovedou
    hass.services.async_register(
        DOMAIN,
        SERVICE_ANALYZE,
        handle_analyze,
        supports_response=SupportsResponse.OPTIONAL,
    )

    # Automaticke spustenie po starte Home Assistanta
    async def on_ha_started(event: Any) -> None:
        await run_analysis_and_sync()

    if hass.is_running:
        hass.async_create_task(run_analysis_and_sync())
    else:
        unsub_start = hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STARTED, on_ha_started
        )
        listeners.append(unsub_start)

    # Automaticke spustenie pri reloade automatizacii v HA
    async def on_automation_reloaded(event: Any) -> None:
        logger.debug("Prijata udalost automation_reloaded, spustam analyzu...")
        await run_analysis_and_sync()

    unsub_reload = hass.bus.async_listen("automation_reloaded", on_automation_reloaded)
    listeners.append(unsub_reload)

    # Automaticke spustenie pri zmene stitkov alebo device_class v registroch HA
    async def on_registry_updated(event: Any) -> None:
        if not hass.is_running:
            return
        if event.event_type != "label_registry_updated":
            if event.data.get("action") != "update":
                return
            changes = event.data.get("changes") or {}
            if "labels" not in changes and "device_class" not in changes:
                return
        logger.debug("Prijata zmena v registri (%s), spustam analyzu...", event.event_type)
        await run_analysis_and_sync()

    for registry_event in (
        "entity_registry_updated",
        "device_registry_updated",
        "label_registry_updated",
    ):
        listeners.append(hass.bus.async_listen(registry_event, on_registry_updated))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    domain_data = hass.data.get(DOMAIN, {})

    # Odregistrujeme vsetky listenery udalosti
    listeners = domain_data.get("listeners", [])
    for unsub in listeners:
        unsub()
    domain_data["listeners"] = []

    # Odregistrujeme sluzbu analyze
    hass.services.async_remove(DOMAIN, SERVICE_ANALYZE)
    return True
