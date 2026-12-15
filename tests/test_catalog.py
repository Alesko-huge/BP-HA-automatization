from pathlib import Path

from core.catalog import load_rules


def test_load_default_catalog_metadata():
    catalog_path = (
        Path(__file__).parent.parent
        / "custom_components"
        / "automation_reliability"
        / "rules.yaml"
    )
    rules = load_rules(catalog_path)
    assert len(rules) >= 1

    rule_03 = next(r for r in rules if r.id == "RULE-03")
    assert rule_03.layer == 3
    assert rule_03.incident_refs == ["INC-07"]
    assert rule_03.params == {"non_single_severity": "warning"}


def test_load_rule_with_params_and_metadata(tmp_path: Path):
    yaml_file = tmp_path / "rules.yaml"
    yaml_file.write_text(
        """
rules:
  - id: "RULE-08"
    name: "Test rule"
    enabled: true
    severity: "warning"
    layer: 3
    incident_refs:
      - "INC-09"
    check_type: "trigger_for_persistence"
    params:
      min_duration_seconds: 300
      backup_triggers:
        - "time_pattern"
        - "homeassistant"
    message:
      what: "Co je zle"
      why: "Preco"
      how: "Ako opravit"
""",
        encoding="utf-8",
    )

    rules = load_rules(yaml_file)
    assert len(rules) == 1

    rule = rules[0]
    assert rule.id == "RULE-08"
    assert rule.layer == 3
    assert rule.incident_refs == ["INC-09"]
    assert rule.params["min_duration_seconds"] == 300
    assert rule.params["backup_triggers"] == ["time_pattern", "homeassistant"]
