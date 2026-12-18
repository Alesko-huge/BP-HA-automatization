# Home Assistant Automation Reliability Analyzer

Custom integrácia pre Home Assistant (bakalárska práca), ktorá kontroluje konfigurácie automatizácií na vybrané chyby spoľahlivosti a zobrazuje ich v sekcii Opravy (Repairs). Pravidlá sú definované externe v `rules.yaml` a samotné analytické jadro v `core/` je oddelené od knižníc Home Assistantu.

## Čo je v repozitári

- `custom_components/automation_reliability/` – integrácia pre Home Assistant a analytické jadro (`core/`), pravidlá v `rules.yaml`
- `examples/` – ukážková konfigurácia (`configuration.yaml`, `automations.yaml`) na rýchle vyskúšanie
- `tests/` – jednotkové testy jadra
- `docker-compose.yml` – testovacie prostredie s Home Assistant Core `2026.10.4`

## Spustenie v Dockeri

1. Pripravte priečinok `ha_config/` s ukážkovou konfiguráciou:
   ```bash
   mkdir -p ha_config
   cp examples/configuration.yaml examples/automations.yaml ha_config/
   ```
2. Spustite Home Assistant:
   ```bash
   docker compose up -d
   ```
3. Otvorte `http://localhost:8123` a dokončite úvodné nastavenie HA.
4. Pridajte integráciu v **Nastavenia → Zariadenia a služby → Pridať integráciu → Automation Reliability Analyzer**.
5. Nálezy sa zobrazia v **Nastavenia → Systém → Opravy**. Analýza beží automaticky po štarte HA a po reloade automatizácií, prípadne ju možno spustiť ručne v **Vývojárske nástroje → Akcie** (`automation_reliability.analyze`).

Ukážkový súbor `examples/automations.yaml` obsahuje chybné aj opravené automatizácie pre `RULE-03` (chýbajúci `timeout:`) a `RULE-06` (kritické zariadenie bez spätnej väzby).

## Spustenie testov

Testy jadra nevyžadujú spustený Home Assistant:

```bash
python3 -m venv .venv
.venv/bin/pip install pyyaml pytest
.venv/bin/pytest -v
```