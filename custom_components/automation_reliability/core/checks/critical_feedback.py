import re
from typing import Any

from ..helpers import get_automation_alias, is_template, iter_action_sequences, iter_actions
from ..models import AnalysisContext, Finding, FindingMessage, Rule

DEFAULT_CRITICAL_DOMAINS = {"lock", "valve", "cover", "climate"}
IGNORED_SERVICES = {"update_entity", "reload_config_entry"}
ENTITY_ID_RE = re.compile(r"\b([a-z][a-z0-9_]*\.[a-z0-9_]+)\b")


def _extract_action_targets(action: dict[str, Any]) -> list[str]:
    sources: list[Any] = []
    for container_key in ("target", "data"):
        container = action.get(container_key)
        if isinstance(container, dict) and "entity_id" in container:
            sources.append(container["entity_id"])
    if "entity_id" in action:
        sources.append(action["entity_id"])

    targets: list[str] = []
    for source in sources:
        items = source if isinstance(source, list) else [source]
        for item in items:
            if isinstance(item, str) and "." in item and not is_template(item):
                entity_id = item.strip().lower()
                if entity_id not in targets:
                    targets.append(entity_id)
    return targets


def _collect_entity_refs(node: Any, refs: set[str]) -> None:
    if isinstance(node, str):
        refs.update(ENTITY_ID_RE.findall(node.lower()))
    elif isinstance(node, list):
        for item in node:
            _collect_entity_refs(item, refs)
    elif isinstance(node, dict):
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
    domain = entity_id.split(".", 1)[0]
    if domain in critical_domains:
        return True
    if context is None:
        return False
    info = context.entities.get(entity_id)
    return info is not None and context.critical_label in info.labels


def _refs_verify_targets(
    refs: set[str],
    target_entities: list[str],
    context: AnalysisContext | None,
) -> bool:
    # Overenie plati pre tu istu entitu alebo inu entitu z rovnakeho zariadenia
    if not refs:
        return False
    if set(target_entities) & refs:
        return True
    if context is None:
        return False

    target_devices = {
        info.device_id
        for entity_id in target_entities
        if (info := context.entities.get(entity_id)) and info.device_id
    }
    if not target_devices:
        return False

    return any(
        (ref_info := context.entities.get(ref)) is not None
        and ref_info.device_id in target_devices
        for ref in refs
    )


def _has_verification_after(
    remaining_steps: list[Any],
    target_entities: list[str],
    until_refs: set[str],
    context: AnalysisContext | None,
) -> bool:
    if _refs_verify_targets(until_refs, target_entities, context):
        return True

    for _, step in iter_actions(remaining_steps, "rest"):
        if _refs_verify_targets(_extract_verification_refs(step), target_entities, context):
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
    raw_domains = rule.params.get("critical_domains", DEFAULT_CRITICAL_DOMAINS)
    critical_domains = {str(d).strip().lower() for d in raw_domains}
    notify_severity = str(rule.params.get("notify_severity", rule.severity))
    automation_alias = get_automation_alias(automation)

    # Podmienky z repeat.until sa prenesu na vnorenu sekvenciu aj jej podvetvy
    repeat_until_refs: dict[str, set[str]] = {}
    findings: list[Finding] = []

    for seq_path, sequence in iter_action_sequences(automation["actions"], "actions"):
        until_refs: set[str] = set()
        for repeat_path, refs in repeat_until_refs.items():
            if seq_path == repeat_path or seq_path.startswith(f"{repeat_path}["):
                until_refs.update(refs)

        for idx, action in enumerate(sequence):
            if not isinstance(action, dict):
                continue

            repeat_data = action.get("repeat")
            if isinstance(repeat_data, dict) and "until" in repeat_data:
                loop_refs: set[str] = set()
                _collect_entity_refs(repeat_data["until"], loop_refs)
                repeat_until_refs[f"{seq_path}[{idx}].repeat.sequence"] = loop_refs

            raw_service = action.get("action")
            if not isinstance(raw_service, str) or "." not in raw_service:
                continue

            service_domain, service_name = raw_service.strip().lower().split(".", 1)
            if service_domain == "retry" or service_name in IGNORED_SERVICES:
                continue

            critical_targets = [
                entity_id
                for entity_id in _extract_action_targets(action)
                if _is_critical_entity(entity_id, context, critical_domains)
            ]
            if not critical_targets:
                continue

            remaining_steps = sequence[idx + 1 :]
            if not _has_verification_after(remaining_steps, critical_targets, until_refs, context):
                severity = notify_severity if _has_notify_after(remaining_steps) else rule.severity
                what = f"{rule.message.what} ({raw_service} -> {', '.join(critical_targets)})"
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
