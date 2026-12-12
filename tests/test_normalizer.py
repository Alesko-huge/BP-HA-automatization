from core.normalizer import normalize_automation


def test_normalize_triggers_and_wait_for_trigger():
    raw = {
        "alias": "Norm triggers",
        "trigger": {"platform": "state", "entity_id": "binary_sensor.dvere"},
        "condition": {"condition": "state", "entity_id": "light.a", "state": "on"},
        "action": {
            "wait_for_trigger": {
                "trigger": "state",
                "entity_id": "lock.vchod",
                "to": "locked",
            }
        },
    }

    norm = normalize_automation(raw)
    assert norm["triggers"][0]["trigger"] == "state"
    assert norm["triggers"][0]["platform"] == "state"
    assert len(norm["conditions"]) == 1
    assert norm["actions"][0]["wait_for_trigger"][0]["platform"] == "state"
    assert norm["actions"][0]["wait_for_trigger"][0]["trigger"] == "state"
