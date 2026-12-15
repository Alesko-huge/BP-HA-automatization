from pathlib import Path
import pytest

from core.catalog import load_rules
from core.engine import analyze
from core.models import Rule


@pytest.fixture
def rules_catalog() -> list[Rule]:
    # Nacitanie pravidiel z predvoleneho katalogu rules.yaml
    catalog_path = (
        Path(__file__).parent.parent
        / "custom_components"
        / "automation_reliability"
        / "rules.yaml"
    )
    return load_rules(catalog_path)


def test_positive_test_07_missing_timeout(rules_catalog: list[Rule]):
    # Pozitivny test (TEST-07)
    # Automatizacia s wait_for_trigger BEZ timeoutu musi vratit presne 1 nalez s RULE-03
    automation = {
        "alias": "TEST-07",
        "trigger": [
            {
                "platform": "state",
                "entity_id": "binary_sensor.motion",
            }
        ],
        "action": [
            {
                "wait_for_trigger": [
                    {
                        "trigger": "template",
                        "value_template": "{{ is_state('sun.sun', 'above_horizon') }}",
                        "for": {"minutes": 5},
                    }
                ],
                "continue_on_timeout": False,
            }
        ],
    }

    findings = analyze(automation, rules_catalog)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.rule_id == "RULE-03"
    assert finding.automation_alias == "TEST-07"
    assert finding.path == "actions[0].wait_for_trigger"
    assert finding.severity == "error"
    assert finding.message.what != ""
    assert finding.message.why != ""
    assert finding.message.how != ""


def test_negative_test_07_fix_with_timeout(rules_catalog: list[Rule]):
    # Negativny test (TEST-07-FIX)
    # Rovnaka automatizacia S timeoutom '00:15:00' nesmie vratit ziadny nalez
    automation = {
        "alias": "TEST-07-FIX",
        "trigger": [
            {
                "platform": "state",
                "entity_id": "binary_sensor.motion",
            }
        ],
        "action": [
            {
                "wait_for_trigger": [
                    {
                        "trigger": "template",
                        "value_template": "{{ is_state('sun.sun', 'above_horizon') }}",
                        "for": {"minutes": 5},
                    }
                ],
                "timeout": "00:15:00",
                "continue_on_timeout": False,
            }
        ],
    }

    findings = analyze(automation, rules_catalog)
    assert len(findings) == 0


def test_rule_disabled_returns_no_findings(tmp_path: Path):
    # 3. Test vypnutia pravidla
    # Ak je pravidlo v katalogu nastavene na enabled: false, nesmie vratit ziadne nalezy
    disabled_yaml = tmp_path / "rules_disabled.yaml"
    disabled_yaml.write_text(
        """
rules:
  - id: "RULE-03"
    name: "Missing timeout in wait action"
    enabled: false
    severity: "error"
    check_type: "wait_without_timeout"
    message:
      what: "Chyba timeout"
      why: "Nekonecne cakanie"
      how: "Pridat timeout"
""",
        encoding="utf-8",
    )

    # Nacitanie s predvolenym include_disabled=False vyluci pravidlo z katalogu
    rules = load_rules(disabled_yaml, include_disabled=False)
    assert len(rules) == 0

    automation = {
        "alias": "TEST-07",
        "action": [
            {
                "wait_for_trigger": [
                    {"trigger": "template", "value_template": "{{ true }}"}
                ]
            }
        ],
    }
    findings = analyze(automation, rules)
    assert len(findings) == 0

    # Aj keby prislo pravidlo s enabled=False priamo do engine, engine ho preskoci
    disabled_rules = load_rules(disabled_yaml, include_disabled=True)
    assert len(disabled_rules) == 1
    assert disabled_rules[0].enabled is False

    findings_from_disabled = analyze(automation, disabled_rules)
    assert len(findings_from_disabled) == 0


def test_syntax_normalization_old_and_new_syntax(rules_catalog: list[Rule]):
    # Test normalizacie:
    # Pravidlo musi spolahlivo zachytit chybu pri starej (action:, trigger:) aj novej (actions:, triggers:) syntaxi
    old_syntax_automation = {
        "alias": "TEST-OLD-SYNTAX",
        "trigger": {"platform": "state", "entity_id": "binary_sensor.motion"},
        "action": [
            {
                "wait_for_trigger": [
                    {
                        "platform": "template",
                        "value_template": "{{ is_state('sun.sun', 'above_horizon') }}",
                    }
                ]
            }
        ],
    }
    findings_old = analyze(old_syntax_automation, rules_catalog)
    assert len(findings_old) == 1
    assert findings_old[0].rule_id == "RULE-03"
    assert findings_old[0].automation_alias == "TEST-OLD-SYNTAX"
    assert findings_old[0].path == "actions[0].wait_for_trigger"

    new_syntax_automation = {
        "alias": "TEST-NEW-SYNTAX",
        "triggers": [
            {"trigger": "state", "entity_id": "binary_sensor.motion"}
        ],
        "actions": [
            {
                "wait_for_trigger": [
                    {
                        "trigger": "template",
                        "value_template": "{{ is_state('sun.sun', 'above_horizon') }}",
                    }
                ]
            }
        ],
    }
    findings_new = analyze(new_syntax_automation, rules_catalog)
    assert len(findings_new) == 1
    assert findings_new[0].rule_id == "RULE-03"
    assert findings_new[0].automation_alias == "TEST-NEW-SYNTAX"
    assert findings_new[0].path == "actions[0].wait_for_trigger"


def test_wait_template_and_nested_actions(rules_catalog: list[Rule]):
    # Dodatocny test: overenie wait_template a vnorenia (choose, if/then, repeat)
    complex_automation = {
        "alias": "TEST-COMPLEX-NESTED",
        "actions": [
            # wait_template bez timeoutu -> chyba
            {
                "wait_template": "{{ is_state('switch.pump', 'off') }}",
            },
            # Vnorenie v choose
            {
                "choose": [
                    {
                        "conditions": [],
                        "sequence": [
                            {
                                "wait_for_trigger": [{"trigger": "sun"}],
                                # bez timeoutu -> chyba
                            }
                        ],
                    }
                ],
                "default": [
                    {
                        "wait_template": "{{ is_state('light.hall', 'on') }}",
                        "timeout": "00:01:00",  # S timeoutom -> v poriadku
                    }
                ],
            },
            # Vnorenie v if / then
            {
                "if": [],
                "then": [
                    {
                        "wait_for_trigger": [{"trigger": "time"}],
                        # bez timeoutu -> chyba
                    }
                ],
            },
            # Vnorenie v repeat
            {
                "repeat": {
                    "count": 3,
                    "sequence": [
                        {
                            "wait_template": "{{ is_state('lock.front_door', 'locked') }}",
                            # bez timeoutu -> chyba
                        }
                    ],
                }
            },
        ],
    }

    findings = analyze(complex_automation, rules_catalog)
    assert len(findings) == 4

    paths = [f.path for f in findings]
    assert "actions[0].wait_template" in paths
    assert "actions[1].choose[0].sequence[0].wait_for_trigger" in paths
    assert "actions[2].then[0].wait_for_trigger" in paths
    assert "actions[3].repeat.sequence[0].wait_template" in paths


def test_finding_preserves_automation_id(rules_catalog: list[Rule]):
    automations = [
        {
            "id": "auto_with_id",
            "alias": "Rovnaky alias",
            "actions": [{"wait_template": "{{ true }}"}],
        },
        {
            "alias": "Rovnaky alias",
            "actions": [{"wait_template": "{{ false }}"}],
        },
    ]

    findings = analyze(automations, rules_catalog)
    assert len(findings) == 2
    assert findings[0].automation_id == "auto_with_id"
    assert findings[1].automation_id is None


def test_rule_03_severity_depends_on_mode(rules_catalog: list[Rule]):
    # V rezime restart je to warning, v defaultnom single error
    restart_auto = {
        "alias": "Restart wait",
        "mode": "restart",
        "actions": [{"wait_template": "{{ true }}"}],
    }
    findings = analyze(restart_auto, rules_catalog)
    assert len(findings) == 1
    assert findings[0].severity == "warning"

    single_auto = {
        "alias": "Default single wait",
        "actions": [{"wait_template": "{{ true }}"}],
    }
    findings_single = analyze(single_auto, rules_catalog)
    assert len(findings_single) == 1
    assert findings_single[0].severity == "error"


def test_rule_03_empty_zero_and_template_timeout(rules_catalog: list[Rule]):
    automation = {
        "alias": "Timeout edge cases",
        "actions": [
            {"wait_template": "{{ true }}", "timeout": ""},
            {"wait_template": "{{ true }}", "timeout": "00:00:00"},
            {"wait_template": "{{ true }}", "timeout": "{{ states('input_number.t') }}"},
        ],
    }
    findings = analyze(automation, rules_catalog)
    assert [f.path for f in findings] == [
        "actions[0].wait_template",
        "actions[1].wait_template",
    ]
