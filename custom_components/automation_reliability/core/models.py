from dataclasses import dataclass, field
from typing import Any


def normalize_label(label: str) -> str:
    return label.strip().lower().replace("-", "_")


def _normalize_labels(labels: set[str] | list[str] | tuple[str, ...] | None) -> set[str]:
    if not labels:
        return set()
    return {normalize_label(str(label)) for label in labels if str(label).strip()}


class FindingMessage(dict[str, Any]):
    def __init__(self, what: str = "", why: str = "", how: str = "", **kwargs: Any) -> None:
        super().__init__(what=what, why=why, how=how, **kwargs)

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
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if isinstance(self.message, dict) and not isinstance(self.message, FindingMessage):
            self.message = FindingMessage(**self.message)
        if self.params is None:
            self.params = {}
        if self.incident_refs is None:
            self.incident_refs = []


@dataclass
class Finding:
    rule_id: str
    automation_alias: str
    path: str
    severity: str
    message: FindingMessage = field(default_factory=FindingMessage)
    automation_id: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.message, dict) and not isinstance(self.message, FindingMessage):
            self.message = FindingMessage(**self.message)


@dataclass
class EntityInfo:
    entity_id: str
    domain: str = ""
    platform: str = ""
    device_id: str | None = None
    device_class: str | None = None
    labels: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        if not self.domain and "." in self.entity_id:
            self.domain = self.entity_id.split(".", 1)[0].lower()
        else:
            self.domain = self.domain.lower()
        self.platform = self.platform.lower()
        if self.device_class:
            self.device_class = self.device_class.lower()
        self.labels = _normalize_labels(self.labels)


@dataclass
class AnalysisContext:
    entities: dict[str, EntityInfo] = field(default_factory=dict)
    automation_labels: dict[str, set[str]] = field(default_factory=dict)
    sensor_pairings: dict[str, set[str]] = field(default_factory=dict)
    critical_label: str = "critical"
    ignore_label: str = "reliability_ignore"

    def __post_init__(self) -> None:
        self.critical_label = normalize_label(self.critical_label)
        self.ignore_label = normalize_label(self.ignore_label)
        self.automation_labels = {
            str(key): _normalize_labels(labels)
            for key, labels in self.automation_labels.items()
        }
        self.sensor_pairings = {
            str(key).strip().lower(): {
                str(sensor_id).strip().lower()
                for sensor_id in sensors
                if str(sensor_id).strip()
            }
            for key, sensors in self.sensor_pairings.items()
        }
