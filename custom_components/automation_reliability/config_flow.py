from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class AutomationReliabilityConfigFlow(ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    # Verzia konfiguracneho toku
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        # Nastavime unikatne ID integracie podla DOMAIN
        await self.async_set_unique_id(DOMAIN)
        # Zabranime viacnasobnemu pridaniu tej istej integracie
        self._abort_if_unique_id_configured()

        # Ak pouzivatel potvrdil formular, vytvorime config entry
        if user_input is not None:
            return self.async_create_entry(
                title="Automation Reliability Analyzer",
                data={},
            )

        # Zobrazime jednoduchy potvrdzujuci dialog
        return self.async_show_form(step_id="user")
