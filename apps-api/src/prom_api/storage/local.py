from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from prom_api.models import (
    CareGroup,
    EmiSession,
    SocioSession,
    MeasurementWave,
    Patient,
    QuestionnaireRegistryEntry,
    SurveySession,
    Therapist,
    Therapy,
    utcnow,
)
from prom_api.storage.paths import assert_safe_segment, resolve_under
from prom_api.waves.access_code import normalize_access_code


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


class LocalDataStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "patients").mkdir(exist_ok=True)
        (self.root / "surveys").mkdir(exist_ok=True)
        (self.root / "waves").mkdir(exist_ok=True)
        (self.root / "therapies").mkdir(exist_ok=True)
        (self.root / "therapists").mkdir(exist_ok=True)
        (self.root / "groups").mkdir(exist_ok=True)
        (self.root / "emi_sessions").mkdir(exist_ok=True)
        (self.root / "socio_sessions").mkdir(exist_ok=True)
        (self.root / "questionnaires").mkdir(exist_ok=True)
        (self.root / "conversations").mkdir(exist_ok=True)

    def list_patients(self) -> list[Patient]:
        out: list[Patient] = []
        for p in sorted((self.root / "patients").glob("*.json")):
            out.append(Patient.model_validate(_read_json(p, {})))
        return out

    def get_patient(self, patient_id: str) -> Patient | None:
        assert_safe_segment(patient_id, field="patient_id")
        path = resolve_under(self.root, "patients", f"{patient_id}.json")
        if not path.exists():
            return None
        return Patient.model_validate(_read_json(path, {}))

    def upsert_patient(self, patient: Patient) -> Patient:
        assert_safe_segment(patient.id, field="patient_id")
        patient.updated_at = utcnow()
        path = resolve_under(self.root, "patients", f"{patient.id}.json")
        _write_json(path, patient.model_dump(mode="json"))
        return patient

    def get_survey(self, uuid: str) -> SurveySession | None:
        assert_safe_segment(uuid, field="survey_uuid")
        path = resolve_under(self.root, "surveys", f"{uuid}.json")
        if not path.exists():
            return None
        return SurveySession.model_validate(_read_json(path, {}))

    def upsert_survey(self, session: SurveySession) -> SurveySession:
        assert_safe_segment(session.uuid, field="survey_uuid")
        session.updated_at = utcnow()
        if session.status == "completed" and (
            session.respondent_age is None or session.respondent_sex not in ("m", "f")
        ):
            from prom_api.clinic.norms_demographics import store_respondent_demographics

            store_respondent_demographics(session, self.get_patient(session.patient_id))
        path = resolve_under(self.root, "surveys", f"{session.uuid}.json")
        _write_json(path, session.model_dump(mode="json"))
        return session

    def list_surveys_for_patient(self, patient_id: str) -> list[SurveySession]:
        assert_safe_segment(patient_id, field="patient_id")
        return [s for s in self._all_surveys() if s.patient_id == patient_id]

    def _all_surveys(self) -> list[SurveySession]:
        out: list[SurveySession] = []
        for p in (self.root / "surveys").glob("*.json"):
            out.append(SurveySession.model_validate(_read_json(p, {})))
        return out

    def get_wave(self, wave_id: str) -> MeasurementWave | None:
        assert_safe_segment(wave_id, field="wave_id")
        path = resolve_under(self.root, "waves", f"{wave_id}.json")
        if not path.exists():
            return None
        return MeasurementWave.model_validate(_read_json(path, {}))

    def upsert_wave(self, wave: MeasurementWave) -> MeasurementWave:
        assert_safe_segment(wave.id, field="wave_id")
        wave.updated_at = utcnow()
        path = resolve_under(self.root, "waves", f"{wave.id}.json")
        _write_json(path, wave.model_dump(mode="json"))
        index = _read_json(self.root / "wave_codes.json", {})
        index[normalize_access_code(wave.access_code)] = wave.id
        _write_json(self.root / "wave_codes.json", index)
        return wave

    def list_waves_for_patient(self, patient_id: str) -> list[MeasurementWave]:
        assert_safe_segment(patient_id, field="patient_id")
        out: list[MeasurementWave] = []
        for p in (self.root / "waves").glob("*.json"):
            wave = MeasurementWave.model_validate(_read_json(p, {}))
            if wave.patient_id == patient_id:
                out.append(wave)
        return out

    def get_wave_by_access_code(self, code: str) -> MeasurementWave | None:
        key = normalize_access_code(code)
        index = _read_json(self.root / "wave_codes.json", {})
        wave_id = index.get(key)
        if not wave_id:
            # Fallback: linear scan (Legacy / fehlender Index)
            for p in (self.root / "waves").glob("*.json"):
                wave = MeasurementWave.model_validate(_read_json(p, {}))
                if normalize_access_code(wave.access_code) == key:
                    return wave
            return None
        return self.get_wave(str(wave_id))

    def list_therapies(self) -> list[Therapy]:
        out: list[Therapy] = []
        for p in sorted((self.root / "therapies").glob("*.json")):
            out.append(Therapy.model_validate(_read_json(p, {})))
        return out

    def get_therapy(self, therapy_id: str) -> Therapy | None:
        assert_safe_segment(therapy_id, field="therapy_id")
        path = resolve_under(self.root, "therapies", f"{therapy_id}.json")
        if not path.exists():
            return None
        return Therapy.model_validate(_read_json(path, {}))

    def upsert_therapy(self, therapy: Therapy) -> Therapy:
        assert_safe_segment(therapy.id, field="therapy_id")
        therapy.updated_at = utcnow()
        path = resolve_under(self.root, "therapies", f"{therapy.id}.json")
        _write_json(path, therapy.model_dump(mode="json"))
        return therapy

    def delete_therapy(self, therapy_id: str) -> bool:
        assert_safe_segment(therapy_id, field="therapy_id")
        path = resolve_under(self.root, "therapies", f"{therapy_id}.json")
        if not path.exists():
            return False
        path.unlink()
        return True

    def list_therapists(self) -> list[Therapist]:
        out: list[Therapist] = []
        for p in sorted((self.root / "therapists").glob("*.json")):
            out.append(Therapist.model_validate(_read_json(p, {})))
        return out

    def get_therapist(self, therapist_id: str) -> Therapist | None:
        assert_safe_segment(therapist_id, field="therapist_id")
        path = resolve_under(self.root, "therapists", f"{therapist_id}.json")
        if not path.exists():
            return None
        return Therapist.model_validate(_read_json(path, {}))

    def upsert_therapist(self, therapist: Therapist) -> Therapist:
        assert_safe_segment(therapist.id, field="therapist_id")
        therapist.updated_at = utcnow()
        path = resolve_under(self.root, "therapists", f"{therapist.id}.json")
        _write_json(path, therapist.model_dump(mode="json"))
        return therapist

    def delete_therapist(self, therapist_id: str) -> bool:
        assert_safe_segment(therapist_id, field="therapist_id")
        path = resolve_under(self.root, "therapists", f"{therapist_id}.json")
        if not path.exists():
            return False
        path.unlink()
        return True

    def list_groups(self) -> list[CareGroup]:
        out: list[CareGroup] = []
        for p in sorted((self.root / "groups").glob("*.json")):
            out.append(CareGroup.model_validate(_read_json(p, {})))
        return out

    def get_group(self, group_id: str) -> CareGroup | None:
        assert_safe_segment(group_id, field="group_id")
        path = resolve_under(self.root, "groups", f"{group_id}.json")
        if not path.exists():
            return None
        return CareGroup.model_validate(_read_json(path, {}))

    def upsert_group(self, group: CareGroup) -> CareGroup:
        assert_safe_segment(group.id, field="group_id")
        group.updated_at = utcnow()
        path = resolve_under(self.root, "groups", f"{group.id}.json")
        _write_json(path, group.model_dump(mode="json"))
        return group

    def delete_group(self, group_id: str) -> bool:
        assert_safe_segment(group_id, field="group_id")
        path = resolve_under(self.root, "groups", f"{group_id}.json")
        if not path.exists():
            return False
        path.unlink()
        return True

    def list_emi_sessions(self) -> list[EmiSession]:
        out: list[EmiSession] = []
        for p in sorted((self.root / "emi_sessions").glob("*.json")):
            out.append(EmiSession.model_validate(_read_json(p, {})))
        return out

    def get_emi_session(self, session_id: str) -> EmiSession | None:
        assert_safe_segment(session_id, field="session_id")
        path = resolve_under(self.root, "emi_sessions", f"{session_id}.json")
        if not path.exists():
            return None
        return EmiSession.model_validate(_read_json(path, {}))

    def upsert_emi_session(self, session: EmiSession) -> EmiSession:
        assert_safe_segment(session.id, field="session_id")
        session.updated_at = utcnow()
        path = resolve_under(self.root, "emi_sessions", f"{session.id}.json")
        _write_json(path, session.model_dump(mode="json"))
        return session

    def list_socio_sessions(self) -> list[SocioSession]:
        out: list[SocioSession] = []
        for path in sorted((self.root / "socio_sessions").glob("*.json")):
            out.append(SocioSession.model_validate(_read_json(path, {})))
        return out

    def get_socio_session(self, session_id: str) -> SocioSession | None:
        assert_safe_segment(session_id, field="session_id")
        path = resolve_under(self.root, "socio_sessions", f"{session_id}.json")
        if not path.exists():
            return None
        return SocioSession.model_validate(_read_json(path, {}))

    def upsert_socio_session(self, session: SocioSession) -> SocioSession:
        assert_safe_segment(session.id, field="session_id")
        session.updated_at = utcnow()
        path = resolve_under(self.root, "socio_sessions", f"{session.id}.json")
        _write_json(path, session.model_dump(mode="json"))
        return session

    def list_questionnaires(self) -> list[QuestionnaireRegistryEntry]:
        out: list[QuestionnaireRegistryEntry] = []
        for p in sorted((self.root / "questionnaires").glob("*.json")):
            out.append(QuestionnaireRegistryEntry.model_validate(_read_json(p, {})))
        return out

    def get_questionnaire(self, questionnaire_id: str) -> QuestionnaireRegistryEntry | None:
        assert_safe_segment(questionnaire_id, field="questionnaire_id")
        path = resolve_under(self.root, "questionnaires", f"{questionnaire_id}.json")
        if not path.exists():
            return None
        return QuestionnaireRegistryEntry.model_validate(_read_json(path, {}))

    def upsert_questionnaire(self, entry: QuestionnaireRegistryEntry) -> QuestionnaireRegistryEntry:
        assert_safe_segment(entry.id, field="questionnaire_id")
        entry.updated_at = utcnow()
        path = resolve_under(self.root, "questionnaires", f"{entry.id}.json")
        _write_json(path, entry.model_dump(mode="json"))
        return entry

    def get_app_settings(self) -> dict[str, Any]:
        return _read_json(self.root / "app_settings.json", {})

    def set_app_settings(self, values: dict[str, Any]) -> dict[str, Any]:
        current = self.get_app_settings()
        current.update(values)
        _write_json(self.root / "app_settings.json", current)
        return current

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        assert_safe_segment(conversation_id, field="conversation_id")
        path = resolve_under(self.root, "conversations", f"{conversation_id}.json")
        if not path.exists():
            return None
        return _read_json(path, None)

    def upsert_conversation(self, conversation: dict[str, Any]) -> dict[str, Any]:
        cid = assert_safe_segment(conversation["id"], field="conversation_id")
        path = resolve_under(self.root, "conversations", f"{cid}.json")
        _write_json(path, conversation)
        return conversation


class LocalVectorStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "index.json"

    def _load(self) -> dict[str, Any]:
        return _read_json(self.index_path, {"points": {}})

    def _save(self, data: dict[str, Any]) -> None:
        _write_json(self.index_path, data)

    def upsert(self, point_id: str, vector: list[float], payload: dict[str, Any]) -> None:
        assert_safe_segment(point_id, field="point_id")
        data = self._load()
        data["points"][point_id] = {"vector": vector, "payload": payload}
        self._save(data)

    def search(
        self,
        vector: list[float],
        top_k: int = 6,
        patient_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        data = self._load()
        scored: list[tuple[float, dict[str, Any]]] = []
        for pid, point in data.get("points", {}).items():
            payload = point.get("payload") or {}
            if patient_ids is not None and str(payload.get("patient_id") or "") not in patient_ids:
                continue
            score = _cosine(vector, point.get("vector") or [])
            scored.append((score, {"id": pid, "score": score, "payload": payload}))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [s[1] for s in scored[:top_k]]


class LocalGraphStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "patients.json"

    def _load(self) -> dict[str, Any]:
        return _read_json(self.path, {"patients": {}})

    def _save(self, data: dict[str, Any]) -> None:
        _write_json(self.path, data)

    def upsert_patient_node(self, patient: Patient) -> None:
        assert_safe_segment(patient.id, field="patient_id")
        data = self._load()
        data["patients"][patient.id] = {
            "id": patient.id,
            "age": patient.age,
            "sex": patient.sex,
            "diagnoses": patient.diagnoses,
            "medications": [
                m.model_dump() if hasattr(m, "model_dump") else dict(m) for m in patient.medications
            ],
            "external_ref": patient.external_ref,
            "patient_number": patient.patient_number,
            "first_name": patient.first_name,
            "last_name": patient.last_name,
            "care_setting": patient.care_setting,
            "primary_diagnosis": patient.primary_diagnosis,
            "admitted_at": patient.admitted_at.isoformat() if patient.admitted_at else None,
            "discharged_at": patient.discharged_at.isoformat() if patient.discharged_at else None,
            "discharge_notes": patient.discharge_notes,
            "in_treatment": patient.discharged_at is None,
            "is_admitted": patient.admitted_at is not None,
            "emi_score": patient.emi_score,
        }
        self._save(data)

    def similar(
        self,
        *,
        diagnoses: list[str],
        age: int | None,
        sex: str | None,
        limit: int = 10,
        exclude_id: str | None = None,
    ) -> list[dict[str, Any]]:
        data = self._load()
        diag_set = {d.strip().lower() for d in diagnoses if d.strip()}
        ranked: list[tuple[float, dict[str, Any]]] = []
        for pid, node in data.get("patients", {}).items():
            if exclude_id and pid == exclude_id:
                continue
            score = 0.0
            node_diag = {d.strip().lower() for d in node.get("diagnoses") or []}
            overlap = len(diag_set & node_diag)
            if diag_set:
                score += overlap / max(len(diag_set), 1)
            if sex and node.get("sex") == sex:
                score += 0.5
            if age is not None and node.get("age") is not None:
                diff = abs(int(node["age"]) - int(age))
                score += max(0.0, 1.0 - diff / 20.0)
            ranked.append((score, {**node, "score": round(score, 3)}))
        ranked.sort(key=lambda x: x[0], reverse=True)
        return [r[1] for r in ranked[:limit] if r[0] > 0]


class LocalDocumentStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _key_path(self, key: str) -> Path:
        parts = [p for p in key.replace("\\", "/").split("/") if p]
        if not parts or any(p == ".." for p in parts):
            raise ValueError(f"Ungültiger document key: {key!r}")
        for p in parts:
            assert_safe_segment(p, field="document_key")
        return resolve_under(self.root, *parts)

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        path = self._key_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        meta = path.with_suffix(path.suffix + ".meta.json")
        _write_json(meta, {"content_type": content_type, "key": key})
        return key

    def get(self, key: str) -> bytes | None:
        path = self._key_path(key)
        if not path.exists():
            return None
        return path.read_bytes()

    def exists(self, key: str) -> bool:
        try:
            return self._key_path(key).exists()
        except ValueError:
            return False


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)
