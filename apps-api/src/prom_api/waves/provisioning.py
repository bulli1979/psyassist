from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

from prom_api.catalog import load_catalog
from prom_api.models import MeasurementWave, Patient, SurveySession, utcnow
from prom_api.questionnaires.registry import get_registry_entry, list_registry_questionnaires
from prom_api.waves.access_code import generate_access_code, normalize_access_code
from prom_api.waves.plan import WavePlan, WavePlanEntry, load_wave_plan, treatment_code
from prom_api.waves.window import wave_window_state

if TYPE_CHECKING:
    from prom_api.storage.factory import StorageBundle


def _active_wave_plan(storage: StorageBundle, patient: Patient) -> WavePlan:
    allowed = {q["id"] for q in list_registry_questionnaires(storage, active_only=True)}
    return load_wave_plan(
        storage,
        seed=True,
        allowed_questionnaire_ids=allowed,
        care_setting=patient.care_setting or "stationaer",
    )


def list_waves_for_patient(storage: StorageBundle, patient_id: str) -> list[MeasurementWave]:
    waves = storage.data.list_waves_for_patient(patient_id)
    return sorted(waves, key=lambda w: (w.treatment_number, w.wave_number))


def _treatment_number(patient: Patient) -> int:
    return max(1, int(patient.current_treatment_number or 1))


def _wave_key(wave: MeasurementWave) -> tuple[int, int]:
    return (wave.treatment_number, wave.wave_number)


def provision_waves_for_patient(
    storage: StorageBundle,
    patient: Patient,
    *,
    force: bool = False,
    wave_numbers: set[int] | None = None,
    treatment_number: int | None = None,
) -> list[MeasurementWave]:
    """Legt Wellen + Sessions für eine Behandlung an.

    Standard: nur MZ 1. Weitere MZ erst mit Aufnahmedatum (siehe ensure_admission_waves),
    außer Ambulant (nur MZ 1).
    """
    tx = treatment_number if treatment_number is not None else _treatment_number(patient)
    existing = {
        _wave_key(w): w
        for w in storage.data.list_waves_for_patient(patient.id)
        if w.treatment_number == tx
    }
    plan = _active_wave_plan(storage, patient)
    wanted = wave_numbers or {1}
    wave_by_number: dict[int, MeasurementWave] = {k[1]: v for k, v in existing.items()}

    for entry in plan.waves:
        if entry.wave_number not in wanted:
            continue
        if (tx, entry.wave_number) in existing and not force:
            continue

        valid_from = _compute_valid_from(patient, entry, wave_by_number)
        valid_until = valid_from + timedelta(days=plan.open_days)
        code = _unique_code(storage)
        human = entry.label or f"MZ {entry.wave_number}"
        wave = MeasurementWave(
            patient_id=patient.id,
            treatment_number=tx,
            wave_number=entry.wave_number,
            label=f"{treatment_code(tx, entry.wave_number)} · {human}",
            description=(entry.description or "").strip(),
            access_code=code,
            questionnaire_ids=list(entry.questionnaire_ids),
            valid_from=valid_from,
            valid_until=valid_until,
        )
        session_uuids: list[str] = []
        for qid in entry.questionnaire_ids:
            catalog = load_catalog(qid)
            session = SurveySession(
                patient_id=patient.id,
                questionnaire_id=qid,
                wave_id=wave.id,
                definition_version=catalog.version,
                status="draft",
            )
            storage.data.upsert_survey(session)
            session_uuids.append(session.uuid)
        wave.session_uuids = session_uuids
        storage.data.upsert_wave(wave)
        wave_by_number[entry.wave_number] = wave

    return list_waves_for_patient(storage, patient.id)


def ensure_admission_waves(storage: StorageBundle, patient: Patient) -> list[MeasurementWave]:
    """Mit Aufnahmedatum: fehlende MZ der aktuellen Behandlung anlegen und terminieren."""
    if patient.admitted_at is None:
        return list_waves_for_patient(storage, patient.id)

    tx = _treatment_number(patient)
    plan = _active_wave_plan(storage, patient)
    existing = {
        w.wave_number
        for w in storage.data.list_waves_for_patient(patient.id)
        if w.treatment_number == tx
    }

    if patient.care_setting == "ambulant":
        if 1 not in existing:
            provision_waves_for_patient(storage, patient, wave_numbers={1}, treatment_number=tx)
        return reschedule_waves_for_admission(storage, patient)

    missing = {entry.wave_number for entry in plan.waves if entry.wave_number not in existing}
    if missing:
        provision_waves_for_patient(storage, patient, wave_numbers=missing, treatment_number=tx)
    return reschedule_waves_for_admission(storage, patient)


def reschedule_waves_for_admission(
    storage: StorageBundle, patient: Patient
) -> list[MeasurementWave]:
    """Nach Setzen/Ändern von admitted_at: valid_from der MZ ≥ 2 der aktuellen Behandlung."""
    if patient.admitted_at is None:
        return list_waves_for_patient(storage, patient.id)

    plan = _active_wave_plan(storage, patient)
    tx = _treatment_number(patient)
    waves = {
        w.wave_number: w
        for w in storage.data.list_waves_for_patient(patient.id)
        if w.treatment_number == tx
    }
    if not waves:
        return provision_waves_for_patient(storage, patient, wave_numbers={1}, treatment_number=tx)

    wave5_from = None
    for entry in plan.waves:
        wave = waves.get(entry.wave_number)
        if not wave:
            continue
        human = entry.label or f"MZ {entry.wave_number}"
        wave.label = f"{treatment_code(tx, entry.wave_number)} · {human}"
        wave.description = (entry.description or "").strip()
        if entry.wave_number == 1 or entry.offset_days_from_admission is None:
            storage.data.upsert_wave(wave)
            continue
        valid_from = _compute_valid_from(patient, entry, waves)
        if entry.wave_number == 5:
            wave5_from = valid_from
        if entry.wave_number == 6 and entry.offset_days_from_wave_5 is not None:
            base = wave5_from or (waves[5].valid_from if 5 in waves else None)
            if base is not None:
                valid_from = base + timedelta(days=entry.offset_days_from_wave_5)
        wave.valid_from = valid_from
        wave.valid_until = valid_from + timedelta(days=plan.open_days)
        wave.updated_at = utcnow()
        storage.data.upsert_wave(wave)
        waves[entry.wave_number] = wave
    return list_waves_for_patient(storage, patient.id)


def start_new_treatment(
    storage: StorageBundle,
    patient: Patient,
    *,
    admitted_at=None,
) -> Patient:
    """Neue Behandlung B{n+1} nach Entlassung / erneuter Einweisung."""
    patient.current_treatment_number = _treatment_number(patient) + 1
    patient.discharged_at = None
    patient.discharge_notes = None
    if admitted_at is not None:
        patient.admitted_at = admitted_at
    patient.updated_at = utcnow()
    storage.data.upsert_patient(patient)
    storage.graph.upsert_patient_node(patient)
    # MZ1 der neuen Behandlung
    provision_waves_for_patient(
        storage,
        patient,
        wave_numbers={1},
        treatment_number=patient.current_treatment_number,
    )
    if patient.admitted_at is not None:
        ensure_admission_waves(storage, patient)
    return patient


def access_wave_by_code(storage: StorageBundle, raw_code: str) -> dict[str, Any]:
    """Public: Code → Welle und ihre Fragebögen, wenn das Fenster offen ist."""
    code = normalize_access_code(raw_code)
    if len(code) < 4:
        raise ValueError("Code ungültig")

    wave = storage.data.get_wave_by_access_code(code)
    if not wave:
        raise LookupError("Code unbekannt")

    now = utcnow()
    state = wave_window_state(wave, now=now)
    window_open = state == "open"
    items: list[dict[str, Any]] = []

    for uuid in wave.session_uuids:
        session = storage.data.get_survey(uuid)
        if not session:
            continue
        if session.status == "draft" and state == "expired":
            session.status = "missed"
            storage.data.upsert_survey(session)
            continue
        if not window_open or session.status not in {"draft", "completed"}:
            continue
        qid = session.questionnaire_id or _questionnaire_id_from_version(session.definition_version)
        entry = get_registry_entry(storage, qid) if qid else None
        items.append(
            {
                "questionnaire_id": qid,
                "title": (entry.title if entry else None) or _questionnaire_title(qid),
                "file": entry.file if entry else None,
                "session_uuid": session.uuid,
                "status": session.status,
                "fillable": session.status == "draft",
            }
        )

    return {
        "wave_number": wave.wave_number,
        "treatment_number": wave.treatment_number,
        "code_label": wave.code_label,
        "label": wave.label,
        "valid_from": wave.valid_from.isoformat(),
        "valid_until": wave.valid_until.isoformat(),
        "window_open": window_open,
        "window_state": state,
        "access_code": wave.access_code,
        "questionnaires": items,
        "all_done": window_open and bool(items) and not any(item["fillable"] for item in items),
        "release_message": (
            None
            if window_open
            else (
                f"Noch nicht freigegeben. Freigabe ab {wave.valid_from.date().isoformat()}."
                if state == "not_yet"
                else f"Ausfüllfenster abgelaufen (bis {wave.valid_until.date().isoformat()})."
            )
        ),
    }


def _compute_valid_from(
    patient: Patient,
    entry: WavePlanEntry,
    wave_by_number: dict[int, MeasurementWave],
):
    now = utcnow()
    if entry.wave_number == 1 or entry.offset_days_from_admission is None:
        return now

    if entry.offset_days_from_wave_5 is not None:
        w5 = wave_by_number.get(5)
        if w5 is not None:
            return w5.valid_from + timedelta(days=entry.offset_days_from_wave_5)
        if patient.admitted_at is not None:
            return patient.admitted_at + timedelta(days=56 + entry.offset_days_from_wave_5)
        return now + timedelta(days=56 + entry.offset_days_from_wave_5)

    if patient.admitted_at is not None:
        return patient.admitted_at + timedelta(days=int(entry.offset_days_from_admission or 0))

    return now + timedelta(days=int(entry.offset_days_from_admission or 0))


def _unique_code(storage: StorageBundle, attempts: int = 20) -> str:
    for _ in range(attempts):
        code = generate_access_code()
        if storage.data.get_wave_by_access_code(code) is None:
            return code
    raise RuntimeError("Konnte keinen eindeutigen Access-Code erzeugen")


def _questionnaire_id_from_version(version: str | None) -> str | None:
    if not version:
        return None
    head, _, _ = version.partition("-")
    return head or None


def _questionnaire_title(qid: str | None) -> str:
    if not qid:
        return "Fragebogen"
    try:
        return load_catalog(qid).title
    except Exception:
        return qid
