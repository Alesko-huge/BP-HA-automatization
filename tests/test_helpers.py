from core.helpers import (
    get_automation_alias,
    get_automation_mode,
    is_template,
    iter_action_sequences,
    iter_actions,
    parse_duration_seconds,
)


def test_is_template():
    assert is_template("{{ states('sensor.temp') }}") is True
    assert is_template("{% if true %}on{% endif %}") is True
    assert is_template("00:15:00") is False


def test_automation_alias_and_mode_defaults():
    assert get_automation_alias({"alias": "Svetlo", "id": "id_1"}) == "Svetlo"
    assert get_automation_alias({"id": "id_1"}) == "id_1"
    assert get_automation_alias({}) == "unnamed_automation"

    assert get_automation_mode({}) == "single"
    assert get_automation_mode({"mode": " Restart "}) == "restart"


def test_parse_duration_seconds():
    assert parse_duration_seconds(30) == 30.0
    assert parse_duration_seconds("00:15:00") == 900.0
    assert parse_duration_seconds("01:30") == 5400.0
    assert parse_duration_seconds({"hours": 1, "minutes": 30}) == 5400.0
    assert parse_duration_seconds("{{ states('input_number.cas') }}") is None
    assert parse_duration_seconds(True) is None
    assert parse_duration_seconds("") is None


def test_iter_actions_and_sequences_nested():
    actions = [
        {
            "choose": [
                {"conditions": [], "sequence": [{"delay": "00:01:00"}]}
            ],
            "default": [{"action": "light.turn_off"}],
        },
        {
            "if": [],
            "then": [{"action": "switch.turn_off"}],
        },
        {
            "parallel": [
                {"sequence": [{"action": "switch.turn_on"}]},
                {"wait_template": "{{ true }}"},
            ]
        },
    ]

    paths = [path for path, _ in iter_actions(actions)]
    assert "actions[0].choose[0].sequence[0]" in paths
    assert "actions[0].default[0]" in paths
    assert "actions[1].then[0]" in paths
    assert "actions[2].parallel[0].sequence[0]" in paths
    assert "actions[2].parallel[1][0]" in paths

    sequences = dict(iter_action_sequences(actions))
    assert len(sequences["actions"]) == 3

