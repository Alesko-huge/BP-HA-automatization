import re
from typing import Any

from ..helpers import get_automation_alias, is_template, iter_action_sequences, iter_actions
from ..models import AnalysisContext, Finding, FindingMessage, Rule

DEFAULT_CRITICAL_DOMAINS = {"lock", "valve", "cover", "climate"}
IGNORED_SERVICES = {"update_entity", "reload_config_entry"}
ENTITY_ID_RE = re.compile(r"\b([a-z][a-z0-9_]*\.[a-z0-9_]+)\b")


def _extract_entity_ids(value: Any) -> list[str]:
    items = value if isinstance(value, list) else [value]
    result: list[str] = []
    for item in items:
        if isinstance(item, str) and "." in item and not is_template(item):
            entity_id = item.strip().lower()
            if entity_id not in result:
                result.append(entity_id)
    return result


def _extract_action_targets(action: dict[str, Any]) -> list[str]:
    targets: list[str] = []
    sources = [
        action.get("target", {}).get("entity_id") if isinstance(action.get("target"), dict) else None,
        action.get("data", {}).get("entity_id") if isinstance(action.get("data"), dict) else None,
        action.get("entity_id"),
    ]
    for source in sources:
        if source is None:
            continue
        for entity_id in _extract_entity_ids(source):
            if entity_id not in targets:
                targets.append(entity_id)
    return targets


def _collect_entity_refs(node: Any, refs: set[str]) -> None:
    if isinstance(node, str):
        for match in ENTITY_ID_RE.findall(node.lower()):
            refs.add(match)
        return

    if isinstance(node, list):
        for item in node:
            _collect_entity_refs(item, refs)
        return

    if isinstance(node, dict):
        if "entity_id" in node:
            refs.update(_extract_entity_ids(node["entity_id"]))
        for value in node.values():
            _collect_entity_refs(value, refs)


def _extract_verification_refs(step: dict[str, Any]) -> set[str]:
    refs: set[str] = set()
    for key in ("wait_template", "wait_for_trigger", "if"):
        if key in step:
            _collect_entity_refs(step[key], refs)

    if "condition" in step:
        _collect_entity_refs(step, refs)

    if "choose" in step:
        choose_items = step["choose"] if isinstance(step["choose"], list) else [step["choose"]]
        for item in choose_items:
            if isinstance(item, dict) and "conditions" in item:
                _collect_entity_refs(item["conditions"], refs)

    return refs


def _is_critical_entity(
    entity_id: str,
    context: AnalysisContext | None,
    critical_domains: set[str],
) -> bool:
    info = context.entities.get(entity_id) if context else None
    domain = info.domain if info else entity_id.split(".", 1)[0].lower()
    if domain in critical_domains:
        return True
    return bool(info and context and context.critical_label in info.labels)


def _refs_verify_targets(
    refs: set[str],
    target_entities: list[str],
    context: AnalysisContext | None,
) -> bool:
    # Overenie plati pre tu istu entitu, rovnake zariadenie alebo parovany senzor
    if set(target_entities) & refs:
        return True

    if context is None:
        return False

    allowed_refs: set[str] = set()
    target_devices: set[str] = set()
    for entity_id in target_entities:
        allowed_refs.update(context.sensor_pairings.get(entity_id, set()))
        info = context.entities.get(entity_id)
        if info and info.device_id:
            target_devices.add(info.device_id)

    if refs & allowed_refs:
        return True

    if target_devices:
        for ref in refs:
            ref_info = context.entities.get(ref)
            if ref_info and ref_info.device_id in target_devices:
                return True

    return False


def _has_verification_after(
    remaining_steps: list[Any],
    target_entities: list[str],
    until_refs: set[str],
    context: AnalysisContext | None,
) -> bool:
    if until_refs and _refs_verify_targets(until_refs, target_entities, context):
        return True

    for _, step in iter_actions(remaining_steps, "rest"):
        step_refs = _extract_verification_refs(step)
        if step_refs and _refs_verify_targets(step_refs, target_entities, context):
            return True

    return False


def _has_notify_after(remaining_steps: list[Any]) -> bool:
    for _, step in iter_actions(remaining_steps, "rest"):
        raw_service = step.get("action")
        if isinstance(raw_service, str) and raw_service.strip().lower().startswith("notify."):
            return True
    return False


def check_critical_without_feedback(
    automation: dict[str, Any],
    rule: Rule,
    context: AnalysisContext | None = None,
) -> list[Finding]:
    actions = automation.get("actions", [])
    if not isinstance(actions, list):
        return []

    raw_domains = rule.params.get("critical_domains", DEFAULT_CRITICAL_DOMAINS)
    critical_domains = {str(d).strip().lower() for d in raw_domains}
    notify_severity = str(rule.params.get("notify_severity", rule.severity))
    automation_alias = get_automation_alias(automation)

    # Ulozime si podmienky z repeat.until, aby sa prejavili pri kontrole vnorenej sekvencie
    repeat_until_refs: dict[str, set[str]] = {}
    findings: list[Finding] = []

    for seq_path, sequence in iter_action_sequences(actions, "actions"):
        until_refs = repeat_until_refs.get(seq_path, set())

        for idx, action in enumerate(sequence):
            if not isinstance(action, dict):
                continue

            repeat_data = action.get("repeat")
            if isinstance(repeat_data, dict) and "until" in repeat_data:
                loop_refs: set[str] = set(until_refs)
                _collect_entity_refs(repeat_data["until"], loop_refs)
                repeat_until_refs[f"{seq_path}[{idx}].repeat.sequence"] = loop_refs

            raw_service = action.get("action")
            if not isinstance(raw_service, str) or "." not in raw_service:
                continue

            service_domain, service_name = raw_service.strip().lower().split(".", 1)
            if service_domain == "retry" or service_name in IGNORED_SERVICES:
                continue

            targets = _extract_action_targets(action)
            critical_targets = [
                entity_id
                for entity_id in targets
                if _is_critical_entity(entity_id, context, critical_domains)
            ]
            if not critical_targets:
                continue

            remaining_steps = sequence[idx + 1 :]
            if not _has_verification_after(remaining_steps, critical_targets, until_refs, context):
                severity = notify_severity if _has_notify_after(remaining_steps) else rule.severity
                entities_text = ", ".join(critical_targets)
                what = f"{rule.message.what} ({raw_service} -> {entities_text})"
                how = f"{rule.message.how} (entita: {critical_targets[0]})"
                findings.append(
                    Finding(
                        rule_id=rule.id,
                        automation_alias=automation_alias,
                        path=f"{seq_path}[{idx}].action",
                        severity=severity,
                        message=FindingMessage(
                            what=what,
                            why=rule.message.why,
                            how=how,
                        ),
                    )
                )

    return findings
