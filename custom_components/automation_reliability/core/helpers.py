from typing import Any


def is_template(value: Any) -> bool:
    # Jinja2 sablony sa pri statickej kontrole nedaju vyhodnotit na konkretnu hodnotu
    return isinstance(value, str) and ("{{" in value or "{%" in value)


def get_automation_alias(automation: dict[str, Any]) -> str:
    return str(automation.get("alias") or automation.get("id") or "unnamed_automation")


def get_automation_mode(automation: dict[str, Any]) -> str:
    # V Home Assistante je predvoleny rezim 'single', ak v YAML chyba kluc mode
    raw_mode = automation.get("mode")
    if isinstance(raw_mode, str) and raw_mode.strip():
        return raw_mode.strip().lower()
    return "single"
