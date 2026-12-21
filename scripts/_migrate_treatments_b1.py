"""Migration: alle Patienten → stationär, Wellen → Behandlung B1 (B1-MZ*)."""
from __future__ import annotations

import re

from prom_api.deps import get_storage
from prom_api.waves.plan import (
    load_wave_plan_bundle,
    load_wave_plan_bundle_defaults,
    load_wave_plan_defaults,
)

LABEL_PREFIX = re.compile(r"^B\d+-MZ\d+\s*[·•\-:]?\s*", re.IGNORECASE)


def main() -> None:
    load_wave_plan_bundle_defaults.cache_clear()
    load_wave_plan_defaults.cache_clear()
    storage = get_storage()

    # Wellenplan v2 seed/migrate (inkl. bestehender Fragebogen-Zuordnung)
    bundle = load_wave_plan_bundle(storage, seed=True)
    print(
        "wave_plan settings",
        {
            key: [w.wave_number for w in plan.waves]
            for key, plan in bundle.by_care_setting.items()
        },
    )

    patients = storage.data.list_patients()
    changed_patients = 0
    changed_waves = 0
    for patient in patients:
        dirty = False
        if patient.care_setting != "stationaer":
            patient.care_setting = "stationaer"
            dirty = True
        if not patient.current_treatment_number or patient.current_treatment_number < 1:
            patient.current_treatment_number = 1
            dirty = True
        if dirty:
            storage.data.upsert_patient(patient)
            storage.graph.upsert_patient_node(patient)
            changed_patients += 1

        for wave in storage.data.list_waves_for_patient(patient.id):
            wave_dirty = False
            if getattr(wave, "treatment_number", 1) != 1:
                wave.treatment_number = 1
                wave_dirty = True
            if not getattr(wave, "treatment_number", None):
                wave.treatment_number = 1
                wave_dirty = True
            human = LABEL_PREFIX.sub("", wave.label or "").strip() or f"MZ {wave.wave_number}"
            desired = f"B1-MZ{wave.wave_number} · {human}"
            if wave.label != desired:
                wave.label = desired
                wave_dirty = True
            if wave_dirty:
                storage.data.upsert_wave(wave)
                changed_waves += 1

    g1 = storage.data.get_group("c79a9166-87d6-4b1c-91dd-4cfea825fb92")
    if g1 is not None:
        print("Gruppe 1", g1.name, g1.care_setting)

    print("patients_updated", changed_patients, "of", len(patients))
    print("waves_updated", changed_waves)


if __name__ == "__main__":
    main()
