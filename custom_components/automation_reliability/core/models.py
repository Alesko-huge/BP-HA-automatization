from dataclasses import dataclass, field
from typing import Any


def normalize_label(label: str) -> str:
    return label.strip().lower().replace("-", "_")


def _normalize_labels(labels: set[str] | list[str] | tuple[str, ...] | None) -> set[str]:
    if not labels:
        return set()
    return {normalize_label(str(label)) for label in labels if str(label).strip()}


class FindingMessage(dict[str, Any]):
    def __init__(self, what: str = "", why: str = "", how: str = "") -> None:
        super().__init__(what=what, why=why, how=how)

    @property
    def what(self) -> str:
        return str(self.get("what", ""))

    @property
    def why(self) -> str:
        return str(self.get("why", ""))

    @property
    def how(self) -> str:
        return str(self.get("how", ""))


@dataclass
class Rule:
    id: str
    check_type: str
    severity: str = "error"
    enabled: bool = True
    name: str = ""
    layer: int | None = None
    incident_refs: list[str] = field(default_factory=list)
    params: dict[str, Any] = field(default_factory=dict)
    message: FindingMessage = field(default_factory=FindingMessage)


@dataclass
class Finding:
    rule_id: str
    automation_alias: str
    path: str
    severity: str
    message: FindingMessage = field(default_factory=FindingMessage)
    automation_id: str | None = None


@dataclass
class EntityInfo:
    entity_id: str
    device_id: str | None = None
    labels: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.labels = _normalize_labels(self.labels)


@dataclass
class AnalysisContext:
    entities: dict[str, EntityInfo] = field(default_factory=dict)
    automation_labels: dict[str, set[str]] = field(default_factory=dict)
    critical_label: str = "critical"
    ignore_label: str = "reliability_ignore"

    def __post_init__(self) -> None:
        self.critical_label = normalize_label(self.critical_label)
        self.ignore_label = normalize_label(self.ignore_label)
        self.automation_labels = {
            str(key): _normalize_labels(labels)
            for key, labels in self.automation_labels.items()
        }
