from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(UTC)


class Medication(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    dose: str | None = None
    regimen: str | None = None
    notes: str | None = None
    started_on: date | None = None
    ended_on: date | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


DiagnosisKind = Literal["primary", "secondary_organic", "secondary_psychic"]


class DiagnosisEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    kind: DiagnosisKind
    text: str


CareSetting = Literal["tagesklinik_tk", "stationaer", "ambulant"]


class PatientCreate(BaseModel):
    external_ref: str | None = None  # alias / Legacy; bevorzugt patient_number
    patient_number: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    care_setting: CareSetting | None = None
    age: int | None = None
    sex: Literal["m", "f", "d", "u"] | None = None
    birth_date: date | None = None
    primary_diagnosis: str | None = None
    secondary_diagnosis_organic: str | None = None
    secondary_diagnosis_psychic: str | None = None
    diagnosis_entries: list[DiagnosisEntry] = Field(default_factory=list)
    diagnoses: list[str] = Field(default_factory=list)
    medications: list[Medication] = Field(default_factory=list)
    profile: dict[str, Any] = Field(default_factory=dict)
    group_id: str | None = None
    # Aufnahmedatum optional bei Anlage → steuert MZ 2–n der aktuellen Behandlung
    admitted_at: datetime | None = None
    discharged_at: datetime | None = None
    discharge_notes: str | None = None
    current_treatment_number: int = 1


class PatientUpdate(BaseModel):
    external_ref: str | None = None
    patient_number: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    care_setting: CareSetting | None = None
    age: int | None = None
    sex: Literal["m", "f", "d", "u"] | None = None
    birth_date: date | None = None
    primary_diagnosis: str | None = None
    secondary_diagnosis_organic: str | None = None
    secondary_diagnosis_psychic: str | None = None
    diagnosis_entries: list[DiagnosisEntry] | None = None
    diagnoses: list[str] | None = None
    medications: list[Medication] | None = None
    profile: dict[str, Any] | None = None
    group_id: str | None = None
    admitted_at: datetime | None = None
    discharged_at: datetime | None = None
    discharge_notes: str | None = None
    current_treatment_number: int | None = None


class Patient(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    external_ref: str | None = None
    patient_number: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    care_setting: CareSetting | None = None
    age: int | None = None
    sex: Literal["m", "f", "d", "u"] | None = None
    birth_date: date | None = None
    primary_diagnosis: str | None = None
    secondary_diagnosis_organic: str | None = None
    secondary_diagnosis_psychic: str | None = None
    diagnosis_entries: list[DiagnosisEntry] = Field(default_factory=list)
    diagnoses: list[str] = Field(default_factory=list)
    medications: list[Medication] = Field(default_factory=list)
    profile: dict[str, Any] = Field(default_factory=dict)
    group_id: str | None = None
    admitted_at: datetime | None = None
    discharged_at: datetime | None = None
    discharge_notes: str | None = None
    current_treatment_number: int = 1
    emi_score: int | None = None
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class SurveyItemOption(BaseModel):
    value: int | float | str
    label: str


class SurveyItem(BaseModel):
    id: str
    domain: str | None = None
    label: str
    type: str = "scale"
    options: list[SurveyItemOption] = Field(default_factory=list)


class SurveyDefinition(BaseModel):
    version: str
    title: str
    items: list[SurveyItem]


class SurveySession(BaseModel):
    uuid: str = Field(default_factory=lambda: str(uuid4()))
    patient_id: str
    status: Literal["draft", "completed", "expired", "missed"] = "draft"
    answers: dict[str, Any] = Field(default_factory=dict)
    progress_index: int = 0
    metrics: dict[str, Any] = Field(default_factory=dict)
    definition_version: str | None = None
    questionnaire_id: str | None = None
    wave_id: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    completed_at: datetime | None = None
    # Alter aus dem Altersfeld der Patientenakte, pro Auswertung gespeichert.
    respondent_age: int | None = None
    respondent_sex: str | None = None


class MeasurementWave(BaseModel):
    """Ein Messzeitpunkt innerhalb einer Behandlung — ein Access-Code für alle Bögen."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    patient_id: str
    treatment_number: int = 1
    wave_number: int
    label: str = ""
    description: str = ""
    access_code: str
    questionnaire_ids: list[str] = Field(default_factory=list)
    session_uuids: list[str] = Field(default_factory=list)
    valid_from: datetime
    valid_until: datetime
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    @property
    def code_label(self) -> str:
        """Auswertungsschlüssel z. B. B1-MZ3."""
        return f"B{self.treatment_number}-MZ{self.wave_number}"


class SurveyAnswerUpdate(BaseModel):
    answers: dict[str, Any]
    progress_index: int | None = None


class SurveyAccessRequest(BaseModel):
    code: str = Field(min_length=4, max_length=32)


class Therapy(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class TherapyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class TherapyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)


class Therapist(BaseModel):
    """Leitungsperson für EMI-/Gruppenläufe (Stamm, kein Entra-Account)."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class TherapistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class TherapistUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)


class EmiParticipant(BaseModel):
    patient_id: str
    patient_number: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    status: Literal["open", "done"] = "open"
    emi_score: float | None = None
    completed_at: datetime | None = None


class EmiSession(BaseModel):
    """EMI + Sozio-Lauf, gestartet aus einer Gruppe."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    group_id: str
    group_name: str
    therapy_id: str
    therapy_name: str
    therapist_id: str | None = None  # später optional (Entra); aktuell ungenutzt
    therapist_name: str | None = None
    session_date: str  # YYYY-MM-DD
    group_hour_label: str | None = None
    status: Literal["draft", "in_progress", "completed"] = "in_progress"
    participants: list[EmiParticipant] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class EmiSessionCreate(BaseModel):
    therapy_id: str = Field(min_length=1)
    session_date: str = Field(min_length=8, max_length=32)
    group_hour_label: str | None = Field(default=None, max_length=200)


class EmiScoreEntry(BaseModel):
    patient_id: str = Field(min_length=1)
    emi_score: int | None = Field(default=None, ge=1, le=6)


class EmiScoresUpdate(BaseModel):
    scores: list[EmiScoreEntry] = Field(default_factory=list)


class SocioSheet(BaseModel):
    """Ein Soziobogen einer Gruppenstunde."""

    person_id: str
    kind: Literal["patient", "therapist"]
    name: str
    patient_number: str | None = None
    frage_1: int | None = None
    frage_2: int | None = None
    einfluss: int = 0
    wirklichkeit: int = 0
    gestoert: int = 0
    zusammen: int = 0
    kontakt: int = 0
    wahl_einfluss: str | None = None
    wahl_wirklichkeit: str | None = None
    wahl_gestoert: str | None = None
    wahl_zusammen: str | None = None
    wahl_kontakt: str | None = None
    alpha: bool = False
    beta: bool = False
    omega: bool = False


class SocioSession(BaseModel):
    """Soziogramm-Lauf, gestartet aus einer Gruppe."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    group_id: str
    group_name: str
    therapy_id: str
    therapy_name: str
    session_date: str
    group_hour_label: str | None = None
    status: Literal["in_progress", "completed"] = "in_progress"
    rows: list[SocioSheet] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class SocioSessionCreate(BaseModel):
    therapy_id: str = Field(min_length=1)
    session_date: str = Field(min_length=8, max_length=32)
    group_hour_label: str | None = Field(default=None, max_length=200)


class SocioSheetInput(BaseModel):
    person_id: str = Field(min_length=1)
    frage_1: int
    frage_2: int
    einfluss: int = 0
    wirklichkeit: int = 0
    gestoert: int = 0
    zusammen: int = 0
    kontakt: int = 0
    wahl_einfluss: str | None = None
    wahl_wirklichkeit: str | None = None
    wahl_gestoert: str | None = None
    wahl_zusammen: str | None = None
    wahl_kontakt: str | None = None


class SocioSheetsUpdate(BaseModel):
    rows: list[SocioSheetInput] = Field(default_factory=list)


class CareGroup(BaseModel):
    """Therapiegruppe (nicht mit Graph-Store verwechseln)."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    care_setting: CareSetting
    therapy_ids: list[str] = Field(default_factory=list)
    therapist_ids: list[str] = Field(default_factory=list)
    assignment_params: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class CareGroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    care_setting: CareSetting
    therapy_ids: list[str] = Field(default_factory=list)
    therapist_ids: list[str] = Field(default_factory=list)
    assignment_params: list[str] = Field(default_factory=list)


class CareGroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    care_setting: CareSetting | None = None
    therapy_ids: list[str] | None = None
    therapist_ids: list[str] | None = None
    assignment_params: list[str] | None = None


class QuestionnaireRegistryEntry(BaseModel):
    """DB-Katalogzeile: welcher Bogen welche Frontend-JSON-Datei nutzt."""

    id: str
    title: str
    file: str
    status: Literal["active", "draft", "retired"] = "active"
    version: str | None = None
    is_default: bool = False
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class QuestionnaireRegistryUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    file: str | None = Field(default=None, min_length=1, max_length=200)
    status: Literal["active", "draft", "retired"] | None = None
    version: str | None = None
    is_default: bool | None = None


class ChatRequest(BaseModel):
    message: str
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    citations: list[dict[str, Any]] = Field(default_factory=list)


class AppSettingsPatch(BaseModel):
    values: dict[str, Any]
