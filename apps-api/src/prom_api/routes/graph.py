from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from prom_api.auth import Principal, require_roles
from prom_api.catalog import load_catalog
from prom_api.clinic.group_suggest import suggest_group_for_patient
from prom_api.clinic.measurement_export import measurement_rows
from prom_api.clinic.survey_export import build_survey_workbook
from prom_api.clinic.patient_record import RecordError, normalize_patient, sync_medications
from prom_api.clinic.socio_service import omega_counts
from prom_api.config import Settings, get_settings
from prom_api.deps import get_storage
from prom_api.models import (
    DiagnosisEntry,
    Medication,
    Patient,
    PatientCreate,
    PatientUpdate,
    SurveySession,
    utcnow,
)
from prom_api.storage import StorageBundle
from prom_api.storage.paths import assert_safe_segment
from prom_api.waves.provisioning import (
    ensure_admission_waves,
    list_waves_for_patient,
    provision_waves_for_patient,
    start_new_treatment,
)
from prom_api.waves.status import (
    mark_expired_drafts_missed,
    patient_needs_attention,
    wave_attention_status,
)

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("/patients")
def list_patients(
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    q: str | None = Query(None, description="Suche in Nummer, ID, Diagnosen"),
    status: Literal["active", "discharged", "all"] = Query(
        "active",
        description="active = in Behandlung (kein Austritt), discharged = entlassen, all = alle",
    ),
):
    """Patientenliste mit Kennzahlen für die Klinik-UI."""
    needle = (q or "").strip().casefold()
    group_names = {group.id: group.name for group in storage.data.list_groups()}
    omega_by_patient = omega_counts(storage)
    rows: list[dict[str, Any]] = []
    for patient in _matching_patients(storage, needle, status):
        surveys = storage.data.list_surveys_for_patient(patient.id)
        waves = list_waves_for_patient(storage, patient.id)
        _persist_expired_missed(storage, waves, surveys)
        completed = sum(1 for session in surveys if session.status == "completed")
        attention = patient_needs_attention(waves, surveys)
        payload = patient.model_dump(mode="json")
        payload["survey_count"] = len(surveys)
        payload["completed_survey_count"] = completed
        payload["in_treatment"] = patient.discharged_at is None
        payload["is_admitted"] = patient.admitted_at is not None
        payload["needs_attention"] = attention["needs_attention"]
        payload["attention_wave_numbers"] = attention["attention_wave_numbers"]
        payload["group_name"] = (
            group_names.get(patient.group_id or "") if patient.group_id else None
        )
        payload["omega_count"] = omega_by_patient.get(patient.id, 0)
        rows.append(payload)
    rows.sort(key=_patient_list_sort)
    return rows


def _matching_patients(
    storage: StorageBundle,
    needle: str,
    status: Literal["active", "discharged", "all"],
) -> list[Patient]:
    selected: list[Patient] = []
    for patient in storage.data.list_patients():
        in_treatment = patient.discharged_at is None
        if status == "active" and not in_treatment:
            continue
        if status == "discharged" and in_treatment:
            continue
        if needle and not _patient_matches(patient, needle):
            continue
        selected.append(patient)
    return selected


@router.get("/measurements")
def list_measurements(
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    q: str | None = Query(None, description="Dieselbe Suche wie die Patientenliste"),
    status: Literal["active", "discharged", "all"] = Query("active"),
):
    """Abgeschlossene Messungen der gefilterten Liste, ohne Name und Geburtsdatum."""
    needle = (q or "").strip().casefold()
    return {"rows": measurement_rows(storage, _matching_patients(storage, needle, status))}


@router.get("/measurements.xlsx")
def download_measurements_xlsx(
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    q: str | None = Query(None, description="Dieselbe Suche wie die Patientenliste"),
    status: Literal["active", "discharged", "all"] = Query("active"),
):
    """Alle Befragungen als Excel: ein Blatt je Messzeitpunkt, Fragen und Auswertung als Spalten."""
    needle = (q or "").strip().casefold()
    payload = build_survey_workbook(storage, _matching_patients(storage, needle, status))
    stamp = datetime.now(UTC).date().isoformat()
    return Response(
        content=payload,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="befragungen-{stamp}.xlsx"'},
    )

def _persist_expired_missed(
    storage: StorageBundle,
    waves: list,
    surveys: list,
) -> None:
    """Nach Ablauf offene Drafts als missed speichern."""
    for wave in waves:
        for session in mark_expired_drafts_missed(wave, surveys):
            storage.data.upsert_survey(session)


def _patient_matches(patient: Patient, needle: str) -> bool:
    haystacks = [
        patient.id,
        patient.external_ref or "",
        patient.patient_number or "",
        patient.first_name or "",
        patient.last_name or "",
        patient.care_setting or "",
        patient.primary_diagnosis or "",
        patient.secondary_diagnosis_organic or "",
        patient.secondary_diagnosis_psychic or "",
        " ".join(entry.text for entry in patient.diagnosis_entries),
        " ".join(patient.diagnoses or []),
        patient.sex or "",
        str(patient.age) if patient.age is not None else "",
    ]
    return any(needle in str(part).casefold() for part in haystacks)


def _patient_list_sort(row: dict[str, Any]) -> tuple[int, int, str]:
    admitted = 0 if row.get("is_admitted") else 1
    ref = str(row.get("patient_number") or row.get("external_ref") or row.get("id") or "")
    try:
        return (admitted, 0, f"{int(ref):08d}")
    except ValueError:
        return (admitted, 1, ref.casefold())


def _apply_medications(patient: Patient) -> None:
    try:
        sync_medications(patient)
    except RecordError as exc:
        raise HTTPException(400, str(exc)) from exc


def _calendar_day(moment: datetime) -> date:
    return moment.astimezone(UTC).date() if moment.tzinfo else moment.date()


def _completed_years(birth: date, on: date) -> int:
    years = on.year - birth.year
    if (on.month, on.day) < (birth.month, birth.day):
        years -= 1
    return years


def _apply_derived_age(patient: Patient, *, birth_date_cleared: bool = False) -> None:
    """Alter folgt dem Geburtsdatum. Ohne Aufnahme gilt der heutige Tag."""
    if patient.birth_date is None:
        if birth_date_cleared:
            patient.age = None
        return
    on = (
        _calendar_day(patient.admitted_at)
        if patient.admitted_at is not None
        else datetime.now(UTC).date()
    )
    if patient.birth_date > on:
        return
    patient.age = _completed_years(patient.birth_date, on)


def _validate_patient_dates(patient: Patient) -> None:
    """Geburtsdatum bleibt unabhängig vom Aufnahmedatum und liegt davor."""
    today = datetime.now(UTC).date()
    if patient.birth_date is not None and patient.birth_date > today:
        raise HTTPException(400, "Geburtsdatum liegt in der Zukunft.")
    if patient.birth_date is None or patient.admitted_at is None:
        return
    if patient.birth_date >= _calendar_day(patient.admitted_at):
        raise HTTPException(400, "Geburtsdatum muss vor dem Aufnahmedatum liegen.")


def _waves_payload(
    waves: list,
    settings: Settings,
    surveys: list | None = None,
) -> list[dict[str, Any]]:
    sessions = surveys or []
    rows: list[dict[str, Any]] = []
    for w in waves:
        row = {
            "wave_number": w.wave_number,
            "treatment_number": w.treatment_number,
            "code_label": w.code_label,
            "label": w.label,
            "description": getattr(w, "description", "") or "",
            "access_code": w.access_code,
            "valid_from": w.valid_from.isoformat(),
            "valid_until": w.valid_until.isoformat(),
            "questionnaire_ids": w.questionnaire_ids,
            "code_entry_url": settings.survey_code_entry_url(),
        }
        if sessions:
            row.update(wave_attention_status(w, sessions))
        rows.append(row)
    return rows


def _release_initial_waves(storage: StorageBundle, patient: Patient) -> list | None:
    """MZ 1 der aktuellen Behandlung anlegen (Aufnahme / vor Aufnahme)."""
    tx = max(1, int(patient.current_treatment_number or 1))
    existing = {
        wave.wave_number
        for wave in storage.data.list_waves_for_patient(patient.id)
        if wave.treatment_number == tx
    }
    if 1 in existing:
        return None
    return provision_waves_for_patient(storage, patient, wave_numbers={1}, treatment_number=tx)


def _validate_group_id(storage: StorageBundle, group_id: str | None) -> None:
    if group_id is None:
        return
    if not storage.data.get_group(group_id):
        raise HTTPException(400, "Gruppe nicht gefunden")


@router.post("/patients", status_code=201)
def create_patient(
    body: PatientCreate,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    patient = normalize_patient(
        Patient(**body.model_dump()),
        prefer_entries="diagnosis_entries" in body.model_fields_set,
    )
    _apply_medications(patient)
    _validate_patient_dates(patient)
    _apply_derived_age(patient)
    if not patient.patient_number:
        raise HTTPException(400, "Patientennummer ist Pflicht")
    if not patient.first_name or not patient.last_name:
        raise HTTPException(400, "Vorname und Name sind Pflicht")
    if not patient.care_setting:
        raise HTTPException(400, "Aufenthaltsform ist Pflicht")
    if not patient.primary_diagnosis:
        raise HTTPException(400, "Hauptdiagnose ist Pflicht")
    _validate_group_id(storage, patient.group_id)

    if patient.current_treatment_number < 1:
        patient.current_treatment_number = 1
    storage.data.upsert_patient(patient)
    storage.graph.upsert_patient_node(patient)
    # MZ 1 immer; weitere MZ der Behandlung mit Aufnahmedatum (nicht Ambulant).
    waves = _release_initial_waves(storage, patient) or []
    if patient.admitted_at is not None:
        waves = ensure_admission_waves(storage, patient)
    payload = patient.model_dump(mode="json")
    payload["waves"] = _waves_payload(waves, settings)
    payload["code_entry_url"] = settings.survey_code_entry_url()
    payload["is_admitted"] = patient.admitted_at is not None
    return payload


@router.get("/patients/{patient_id}")
def get_patient(
    patient_id: str,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    patient = storage.data.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient nicht gefunden")
    return patient.model_dump(mode="json")


@router.patch("/patients/{patient_id}")
def update_patient(
    patient_id: str,
    body: PatientUpdate,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    patient = storage.data.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient nicht gefunden")
    data = body.model_dump(exclude_unset=True)
    if "medications" in data and data["medications"] is not None:
        data["medications"] = [Medication.model_validate(m) for m in data["medications"]]
    if "diagnosis_entries" in data and data["diagnosis_entries"] is not None:
        data["diagnosis_entries"] = [
            DiagnosisEntry.model_validate(item) for item in data["diagnosis_entries"]
        ]
    if "group_id" in data:
        _validate_group_id(storage, data["group_id"])
    if "discharge_notes" in data:
        notes = data["discharge_notes"]
        text = notes.strip() if isinstance(notes, str) else ""
        data["discharge_notes"] = text or None
    updated = normalize_patient(
        patient.model_copy(update=data),
        prefer_entries="diagnosis_entries" in data,
    )
    if "medications" in data:
        _apply_medications(updated)
    if not updated.primary_diagnosis:
        raise HTTPException(400, "Hauptdiagnose ist Pflicht")
    _validate_patient_dates(updated)
    _apply_derived_age(
        updated, birth_date_cleared="birth_date" in data and data["birth_date"] is None
    )
    # Erneute Einweisung nach Entlassung → neue Behandlung B{n+1}
    readmit = (
        "admitted_at" in data
        and updated.admitted_at is not None
        and patient.discharged_at is not None
        and (
            patient.admitted_at is None
            or updated.admitted_at.date() > patient.admitted_at.date()
            or "discharged_at" in data
            and data.get("discharged_at") is None
        )
    )
    if readmit:
        updated = start_new_treatment(storage, updated, admitted_at=updated.admitted_at)
        waves = list_waves_for_patient(storage, updated.id)
        payload = updated.model_dump(mode="json")
        payload["is_admitted"] = True
        payload["waves"] = _waves_payload(waves, settings)
        payload["code_entry_url"] = settings.survey_code_entry_url()
        return payload

    updated.updated_at = utcnow()
    storage.data.upsert_patient(updated)
    storage.graph.upsert_patient_node(updated)
    waves = _release_initial_waves(storage, updated)
    if "admitted_at" in data and updated.admitted_at is not None:
        waves = ensure_admission_waves(storage, updated)
    payload = updated.model_dump(mode="json")
    payload["is_admitted"] = updated.admitted_at is not None
    if waves is not None:
        payload["waves"] = _waves_payload(waves, settings)
        payload["code_entry_url"] = settings.survey_code_entry_url()
    return payload


@router.get("/patients/{patient_id}/waves")
def get_patient_waves(
    patient_id: str,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    patient = storage.data.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient nicht gefunden")
    waves = list_waves_for_patient(storage, patient_id)
    if not waves:
        waves = provision_waves_for_patient(storage, patient)
    surveys = storage.data.list_surveys_for_patient(patient_id)
    _persist_expired_missed(storage, waves, surveys)
    rows: list[dict[str, Any]] = []
    for w in waves:
        detail = wave_attention_status(w, surveys)
        rows.append(
            {
                "id": w.id,
                "wave_number": w.wave_number,
                "label": w.label,
                "access_code": w.access_code,
                "valid_from": w.valid_from.isoformat(),
                "valid_until": w.valid_until.isoformat(),
                "questionnaire_ids": w.questionnaire_ids,
                "session_uuids": w.session_uuids,
                "code_entry_url": settings.survey_code_entry_url(),
                **detail,
            }
        )
    return rows


@router.get("/patients/{patient_id}/group-suggestion")
def get_group_suggestion(
    patient_id: str,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    """Vorschlag einer Therapiegruppe aus Kennzahlen der Wellen 1 und 2."""
    patient = storage.data.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient nicht gefunden")
    waves = list_waves_for_patient(storage, patient_id)
    surveys = storage.data.list_surveys_for_patient(patient_id)
    groups = storage.data.list_groups()
    return suggest_group_for_patient(patient, groups, waves, surveys)


@router.post("/patients/{patient_id}/survey-sessions", status_code=201)
def create_survey_session(
    patient_id: str,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
    questionnaire: str | None = None,
):
    patient = storage.data.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient nicht gefunden")
    try:
        catalog = load_catalog(questionnaire)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    qid = questionnaire or catalog.version.split("-", 1)[0]
    session = SurveySession(
        patient_id=patient_id,
        definition_version=catalog.version,
        questionnaire_id=qid,
    )
    storage.data.upsert_survey(session)
    deeplink = settings.survey_deeplink(session.uuid)
    return {
        "session": session.model_dump(mode="json"),
        "deeplink": deeplink,
        "uuid": session.uuid,
        "questionnaire_id": catalog.version.split("-", 1)[0],
    }


@router.get("/patients/{patient_id}/documents/{filename}")
def download_patient_document(
    patient_id: str,
    filename: str,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    assert_safe_segment(patient_id, field="patient_id")
    assert_safe_segment(filename, field="document_key")
    data = storage.documents.get(f"{patient_id}/{filename}")
    if data is None:
        raise HTTPException(404, "Dokument nicht gefunden")
    return Response(content=data, media_type="application/pdf")


@router.get("/patients/{patient_id}/survey-sessions")
def list_patient_surveys(
    patient_id: str,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    return [s.model_dump(mode="json") for s in storage.data.list_surveys_for_patient(patient_id)]


@router.get("/similar")
def similar(
    patient_id: str | None = None,
    age: int | None = None,
    sex: str | None = None,
    diagnoses: str | None = None,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    limit = int(settings.graph.get("similar", {}).get("limit", 10))
    diag_list = [d.strip() for d in (diagnoses or "").split(",") if d.strip()]
    exclude = None
    if patient_id:
        patient = storage.data.get_patient(patient_id)
        if not patient:
            raise HTTPException(404, "Patient nicht gefunden")
        age = patient.age if age is None else age
        sex = patient.sex if sex is None else sex
        diag_list = patient.diagnoses or diag_list
        exclude = patient.id
    results = storage.graph.similar(
        diagnoses=diag_list,
        age=age,
        sex=sex,
        limit=limit,
        exclude_id=exclude,
    )
    # Patienten-App erwartet eine Liste patientenähnlicher Objekte
    return [
        {
            "id": r.get("id"),
            "external_ref": r.get("external_ref"),
            "age": r.get("age") if r.get("age") is not None else 0,
            "sex": r.get("sex") or "u",
            "diagnoses": r.get("diagnoses") or [],
            "medications": r.get("medications") or [],
            "score": r.get("score"),
        }
        for r in results
    ]
