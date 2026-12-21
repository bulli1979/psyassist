"""Registry sync + PDS/LPFS in gespeicherten Wellenplänen ergänzen (laufende Instanz)."""
from __future__ import annotations

import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
_REPO = _SCRIPT.parents[1]
_api_src = _REPO / "apps-api" / "src"
if _api_src.is_dir():
    sys.path.insert(0, str(_api_src))

from prom_api.deps import get_storage  # noqa: E402
from prom_api.questionnaires.registry import list_registry_questionnaires, seed_questionnaires_if_needed  # noqa: E402

NEW_IDS = ("pds_icd11", "lpfs_bf")
ANCHOR = "opd_sf"  # Wellen mit erweitertem Set


def main() -> None:
    storage = get_storage()
    seed_questionnaires_if_needed(storage)
    active = {q["id"] for q in list_registry_questionnaires(storage, active_only=True)}
    missing = [q for q in NEW_IDS if q not in active]
    if missing:
        print("FEHLER: nicht in Registry (JSON fehlt im Image?):", missing)
        raise SystemExit(1)

    settings = storage.data.get_app_settings()
    wp = settings.get("wave_plan")
    if not isinstance(wp, dict):
        print("Kein wave_plan in settings.")
        return

    changed = 0
    by_care = wp.get("by_care_setting") or {}
    for care_key, care_val in by_care.items():
        if not isinstance(care_val, dict):
            continue
        waves = care_val.get("waves") or []
        for wave in waves:
            if not isinstance(wave, dict):
                continue
            ids = list(wave.get("questionnaire_ids") or [])
            if ANCHOR not in ids:
                continue
            before = list(ids)
            for qid in NEW_IDS:
                if qid not in ids:
                    ids.append(qid)
            if ids != before:
                wave["questionnaire_ids"] = ids
                changed += 1
                print(care_key, "MZ", wave.get("wave_number"), "→", ids)

    if changed:
        settings["wave_plan"] = wp
        storage.data.set_app_settings(settings)
    print("Wellen aktualisiert:", changed)
    print("Registry aktiv:", sorted(active))


if __name__ == "__main__":
    main()