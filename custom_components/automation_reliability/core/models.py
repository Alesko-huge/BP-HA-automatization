from dataclasses import dataclass, field
from typing import Any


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
