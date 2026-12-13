from core.helpers import (
    get_automation_alias,
    get_automation_mode,
    is_template,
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

