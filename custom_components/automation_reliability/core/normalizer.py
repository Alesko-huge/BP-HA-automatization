from copy import deepcopy
from typing import Any


def normalize_trigger_step(trigger_step: Any) -> Any:
    if not isinstance(trigger_step, dict):
        return trigger_step

    normalized = dict(trigger_step)

    # Zjednotenie stareho (platform:) a noveho (trigger:) zapisu spustaca
    if "platform" in normalized and "trigger" not in normalized:
        normalized["trigger"] = normalized["platform"]
    elif (
        "trigger" in normalized
        and "platform" not in normalized
        and isinstance(normalized["trigger"], str)
    ):
        normalized["platform"] = normalized["trigger"]

    return normalized


def normalize_action_step(action_step: Any) -> Any:
    # Ak krok nie je slovnik (napr. nespravne naformatovany YAML), vratime ho bez zmeny
    if not isinstance(action_step, dict):
        return action_step

    normalized_step = dict(action_step)

    # Zjednotenie volania sluzieb
    # Aby pravidla fungovali bez ohladu na verziu HA, doplnime chybajuci ekvivalent
    if "service" in normalized_step and "action" not in normalized_step:
        normalized_step["action"] = normalized_step["service"]
    elif (
        "action" in normalized_step
        and "service" not in normalized_step
        and isinstance(normalized_step["action"], str)
    ):
        normalized_step["service"] = normalized_step["action"]

    # Normalizacia vnorených spustacov vo wait_for_trigger
    if "wait_for_trigger" in normalized_step:
        wait_raw = normalized_step["wait_for_trigger"]
        wait_list = wait_raw if isinstance(wait_raw, list) else [wait_raw]
        normalized_step["wait_for_trigger"] = [
            normalize_trigger_step(item) for item in wait_list
        ]

    # Rekurzivne prechadzanie vnorenych vetiev a cyklov
    # Automatizacie v HA mozu obsahovat vetvenia a slucky, v ktorych sa nachadzaju dalsie akcie.
    #  Podmienkove vetvenie 'choose'
    if "choose" in normalized_step:
        choose_data = normalized_step["choose"]
        if isinstance(choose_data, list):
            normalized_choices = []
            for choice_item in choose_data:
                if isinstance(choice_item, dict):
                    choice_copy = dict(choice_item)
                    if "sequence" in choice_copy:
                        sequence_raw = choice_copy["sequence"]
                        sequence_list = sequence_raw if isinstance(sequence_raw, list) else [sequence_raw]
                        choice_copy["sequence"] = [normalize_action_step(step) for step in sequence_list]
                    normalized_choices.append(choice_copy)
                else:
                    normalized_choices.append(choice_item)
            normalized_step["choose"] = normalized_choices
        elif isinstance(choose_data, dict):
            choice_copy = dict(choose_data)
            if "sequence" in choice_copy:
                sequence_raw = choice_copy["sequence"]
                sequence_list = sequence_raw if isinstance(sequence_raw, list) else [sequence_raw]
                choice_copy["sequence"] = [normalize_action_step(step) for step in sequence_list]
            normalized_step["choose"] = choice_copy

    # Predvolena vetva 'default' pre 'choose' (ak ziadna z podmienok neplati)
    if "default" in normalized_step:
        default_data = normalized_step["default"]
        default_list = default_data if isinstance(default_data, list) else [default_data]
        normalized_step["default"] = [normalize_action_step(step) for step in default_list]

    # Podmienka 'if' / 'then' / 'else'
    if "then" in normalized_step:
        then_data = normalized_step["then"]
        then_list = then_data if isinstance(then_data, list) else [then_data]
        normalized_step["then"] = [normalize_action_step(step) for step in then_list]

    if "else" in normalized_step:
        else_data = normalized_step["else"]
        else_list = else_data if isinstance(else_data, list) else [else_data]
        normalized_step["else"] = [normalize_action_step(step) for step in else_list]

    # Cykly 'repeat' (while, until, count)
    if "repeat" in normalized_step and isinstance(normalized_step["repeat"], dict):
        repeat_copy = dict(normalized_step["repeat"])
        if "sequence" in repeat_copy:
            sequence_raw = repeat_copy["sequence"]
            sequence_list = sequence_raw if isinstance(sequence_raw, list) else [sequence_raw]
            repeat_copy["sequence"] = [normalize_action_step(step) for step in sequence_list]
        normalized_step["repeat"] = repeat_copy

    # Blok 'sequence'
    if "sequence" in normalized_step:
        sequence_data = normalized_step["sequence"]
        sequence_list = sequence_data if isinstance(sequence_data, list) else [sequence_data]
        normalized_step["sequence"] = [normalize_action_step(step) for step in sequence_list]

    # Paralelne vykonavanie 'parallel'
    if "parallel" in normalized_step:
        parallel_data = normalized_step["parallel"]
        if isinstance(parallel_data, list):
            normalized_parallel = []
            for parallel_item in parallel_data:
                if isinstance(parallel_item, dict) and "sequence" in parallel_item:
                    parallel_copy = dict(parallel_item)
                    sequence_raw = parallel_copy["sequence"]
                    sequence_list = sequence_raw if isinstance(sequence_raw, list) else [sequence_raw]
                    parallel_copy["sequence"] = [normalize_action_step(step) for step in sequence_list]
                    normalized_parallel.append(parallel_copy)
                elif isinstance(parallel_item, dict):
                    normalized_parallel.append(normalize_action_step(parallel_item))
                else:
                    normalized_parallel.append(parallel_item)
            normalized_step["parallel"] = normalized_parallel

    return normalized_step


def normalize_automation(automation: dict[str, Any]) -> dict[str, Any]:
    # Vytvorime hlboku kopiu, aby sme neupravovali povodny nacitany slovnik
    normalized = deepcopy(automation)

    # Zjednotenie trigger:
    # Zaistime, ze v datach su oba kluce a vzdy obsahuju zoznam (list),
    # aj keby pouzivatel v YAML zadal iba jeden samotny slovnik.
    if "triggers" in normalized:
        triggers_data = normalized["triggers"]
    elif "trigger" in normalized:
        triggers_data = normalized["trigger"]
    else:
        triggers_data = []

    if isinstance(triggers_data, list):
        triggers_list = list(triggers_data)
    elif triggers_data is None:
        triggers_list = []
    else:
        triggers_list = [triggers_data]

    normalized_triggers = [normalize_trigger_step(step) for step in triggers_list]
    normalized["triggers"] = normalized_triggers
    normalized["trigger"] = normalized_triggers

    # Zjednotenie condition / conditions
    if "conditions" in normalized:
        conditions_data = normalized["conditions"]
    elif "condition" in normalized:
        conditions_data = normalized["condition"]
    else:
        conditions_data = []

    if isinstance(conditions_data, list):
        conditions_list = list(conditions_data)
    elif conditions_data is None:
        conditions_list = []
    else:
        conditions_list = [conditions_data]

    normalized["conditions"] = conditions_list
    normalized["condition"] = conditions_list

    # Zjednotenie actions:
    # Podobne zabezpecime zoznam akcnych krokov a rekurzivne v nich znormalizujeme vsetky vnorene vetvenia
    if "actions" in normalized:
        actions_data = normalized["actions"]
    elif "action" in normalized:
        actions_data = normalized["action"]
    else:
        actions_data = []

    if isinstance(actions_data, list):
        actions_list = list(actions_data)
    elif actions_data is None:
        actions_list = []
    else:
        actions_list = [actions_data]

    normalized_actions = [normalize_action_step(step) for step in actions_list]
    normalized["actions"] = normalized_actions
    normalized["action"] = normalized_actions

    return normalized
