from __future__ import annotations

"""Postgres DataStore — optional dependency. Falls back raises if used without psycopg."""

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
)
from prom_api.waves.access_code import normalize_access_code


class PostgresDataStore:
    def __init__(self, url: str) -> None:
        try:
            import psycopg  # type: ignore
        except ImportError as e:
            raise RuntimeError(
                "storage.data.strategy=postgres erfordert psycopg. "
                "pip install psycopg[binary] oder strategy=local nutzen."
            ) from e
        self._psycopg = psycopg
        self.url = url
        self._init_schema()

    def _conn(self):
        return self._psycopg.connect(self.url)

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS patients (
                  id TEXT PRIMARY KEY,
                  payload JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS surveys (
                  uuid TEXT PRIMARY KEY,
                  patient_id TEXT NOT NULL,
                  payload JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS waves (
                  id TEXT PRIMARY KEY,
                  patient_id TEXT NOT NULL,
                  access_code TEXT NOT NULL UNIQUE,
                  payload JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS therapies (
                  id TEXT PRIMARY KEY,
                  payload JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS therapists (
                  id TEXT PRIMARY KEY,
                  payload JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS care_groups (
                  id TEXT PRIMARY KEY,
                  payload JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS emi_sessions (
                  id TEXT PRIMARY KEY,
                  group_id TEXT NOT NULL,
                  payload JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS socio_sessions (
                  id TEXT PRIMARY KEY,
                  group_id TEXT NOT NULL,
                  payload JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS questionnaires (
                  id TEXT PRIMARY KEY,
                  payload JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS conversations (
                  id TEXT PRIMARY KEY,
                  payload JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS app_settings (
                  id INT PRIMARY KEY DEFAULT 1,
                  payload JSONB NOT NULL
                );
                """
            )
            conn.commit()

    def list_patients(self) -> list[Patient]:
        with self._conn() as conn:
            rows = conn.execute("SELECT payload FROM patients").fetchall()
        return [Patient.model_validate(r[0]) for r in rows]

    def get_patient(self, patient_id: str) -> Patient | None:
        with self._conn() as conn:
            row = conn.execute("SELECT payload FROM patients WHERE id=%s", (patient_id,)).fetchone()
        return Patient.model_validate(row[0]) if row else None

    def upsert_patient(self, patient: Patient) -> Patient:
        payload = patient.model_dump(mode="json")
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO patients(id, payload) VALUES (%s, %s::jsonb)
                ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload
                """,
                (patient.id, self._psycopg.types.json.Json(payload)),
            )
            conn.commit()
        return patient

    def get_survey(self, uuid: str) -> SurveySession | None:
        with self._conn() as conn:
            row = conn.execute("SELECT payload FROM surveys WHERE uuid=%s", (uuid,)).fetchone()
        return SurveySession.model_validate(row[0]) if row else None

    def upsert_survey(self, session: SurveySession) -> SurveySession:
        if session.status == "completed" and (
            session.respondent_age is None or session.respondent_sex not in ("m", "f")
        ):
            from prom_api.clinic.norms_demographics import store_respondent_demographics

            store_respondent_demographics(session, self.get_patient(session.patient_id))
        payload = session.model_dump(mode="json")
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO surveys(uuid, patient_id, payload) VALUES (%s, %s, %s::jsonb)
                ON CONFLICT (uuid) DO UPDATE SET payload = EXCLUDED.payload, patient_id = EXCLUDED.patient_id
                """,
                (session.uuid, session.patient_id, self._psycopg.types.json.Json(payload)),
            )
            conn.commit()
        return session

    def list_surveys_for_patient(self, patient_id: str) -> list[SurveySession]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT payload FROM surveys WHERE patient_id=%s", (patient_id,)
            ).fetchall()
        return [SurveySession.model_validate(r[0]) for r in rows]

    def get_wave(self, wave_id: str) -> MeasurementWave | None:
        with self._conn() as conn:
            row = conn.execute("SELECT payload FROM waves WHERE id=%s", (wave_id,)).fetchone()
        return MeasurementWave.model_validate(row[0]) if row else None

    def upsert_wave(self, wave: MeasurementWave) -> MeasurementWave:
        payload = wave.model_dump(mode="json")
        code = normalize_access_code(wave.access_code)
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO waves(id, patient_id, access_code, payload)
                VALUES (%s, %s, %s, %s::jsonb)
                ON CONFLICT (id) DO UPDATE SET
                  patient_id = EXCLUDED.patient_id,
                  access_code = EXCLUDED.access_code,
                  payload = EXCLUDED.payload
                """,
                (wave.id, wave.patient_id, code, self._psycopg.types.json.Json(payload)),
            )
            conn.commit()
        return wave

    def list_waves_for_patient(self, patient_id: str) -> list[MeasurementWave]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT payload FROM waves WHERE patient_id=%s", (patient_id,)
            ).fetchall()
        return [MeasurementWave.model_validate(r[0]) for r in rows]

    def get_wave_by_access_code(self, code: str) -> MeasurementWave | None:
        key = normalize_access_code(code)
        with self._conn() as conn:
            row = conn.execute("SELECT payload FROM waves WHERE access_code=%s", (key,)).fetchone()
        return MeasurementWave.model_validate(row[0]) if row else None

    def list_therapies(self) -> list[Therapy]:
        with self._conn() as conn:
            rows = conn.execute("SELECT payload FROM therapies").fetchall()
        return [Therapy.model_validate(r[0]) for r in rows]

    def get_therapy(self, therapy_id: str) -> Therapy | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload FROM therapies WHERE id=%s", (therapy_id,)
            ).fetchone()
        return Therapy.model_validate(row[0]) if row else None

    def upsert_therapy(self, therapy: Therapy) -> Therapy:
        payload = therapy.model_dump(mode="json")
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO therapies(id, payload) VALUES (%s, %s::jsonb)
                ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload
                """,
                (therapy.id, self._psycopg.types.json.Json(payload)),
            )
            conn.commit()
        return therapy

    def delete_therapy(self, therapy_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM therapies WHERE id=%s", (therapy_id,))
            conn.commit()
            return cur.rowcount > 0

    def list_therapists(self) -> list[Therapist]:
        with self._conn() as conn:
            rows = conn.execute("SELECT payload FROM therapists").fetchall()
        return [Therapist.model_validate(r[0]) for r in rows]

    def get_therapist(self, therapist_id: str) -> Therapist | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload FROM therapists WHERE id=%s", (therapist_id,)
            ).fetchone()
        return Therapist.model_validate(row[0]) if row else None

    def upsert_therapist(self, therapist: Therapist) -> Therapist:
        payload = therapist.model_dump(mode="json")
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO therapists(id, payload) VALUES (%s, %s::jsonb)
                ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload
                """,
                (therapist.id, self._psycopg.types.json.Json(payload)),
            )
            conn.commit()
        return therapist

    def delete_therapist(self, therapist_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM therapists WHERE id=%s", (therapist_id,))
            conn.commit()
            return cur.rowcount > 0

    def list_groups(self) -> list[CareGroup]:
        with self._conn() as conn:
            rows = conn.execute("SELECT payload FROM care_groups").fetchall()
        return [CareGroup.model_validate(r[0]) for r in rows]

    def get_group(self, group_id: str) -> CareGroup | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload FROM care_groups WHERE id=%s", (group_id,)
            ).fetchone()
        return CareGroup.model_validate(row[0]) if row else None

    def upsert_group(self, group: CareGroup) -> CareGroup:
        payload = group.model_dump(mode="json")
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO care_groups(id, payload) VALUES (%s, %s::jsonb)
                ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload
                """,
                (group.id, self._psycopg.types.json.Json(payload)),
            )
            conn.commit()
        return group

    def delete_group(self, group_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM care_groups WHERE id=%s", (group_id,))
            conn.commit()
            return cur.rowcount > 0

    def list_emi_sessions(self) -> list[EmiSession]:
        with self._conn() as conn:
            rows = conn.execute("SELECT payload FROM emi_sessions").fetchall()
        return [EmiSession.model_validate(r[0]) for r in rows]

    def get_emi_session(self, session_id: str) -> EmiSession | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload FROM emi_sessions WHERE id=%s", (session_id,)
            ).fetchone()
        return EmiSession.model_validate(row[0]) if row else None

    def upsert_emi_session(self, session: EmiSession) -> EmiSession:
        payload = session.model_dump(mode="json")
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO emi_sessions(id, group_id, payload) VALUES (%s, %s, %s::jsonb)
                ON CONFLICT (id) DO UPDATE
                  SET group_id = EXCLUDED.group_id, payload = EXCLUDED.payload
                """,
                (session.id, session.group_id, self._psycopg.types.json.Json(payload)),
            )
            conn.commit()
        return session

    def list_socio_sessions(self) -> list[SocioSession]:
        with self._conn() as conn:
            rows = conn.execute("SELECT payload FROM socio_sessions").fetchall()
        return [SocioSession.model_validate(row[0]) for row in rows]

    def get_socio_session(self, session_id: str) -> SocioSession | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload FROM socio_sessions WHERE id=%s", (session_id,)
            ).fetchone()
        return SocioSession.model_validate(row[0]) if row else None

    def upsert_socio_session(self, session: SocioSession) -> SocioSession:
        payload = session.model_dump(mode="json")
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO socio_sessions(id, group_id, payload) VALUES (%s, %s, %s::jsonb)
                ON CONFLICT (id) DO UPDATE
                  SET group_id = EXCLUDED.group_id, payload = EXCLUDED.payload
                """,
                (session.id, session.group_id, self._psycopg.types.json.Json(payload)),
            )
            conn.commit()
        return session

    def list_questionnaires(self) -> list[QuestionnaireRegistryEntry]:
        with self._conn() as conn:
            rows = conn.execute("SELECT payload FROM questionnaires").fetchall()
        return [QuestionnaireRegistryEntry.model_validate(r[0]) for r in rows]

    def get_questionnaire(self, questionnaire_id: str) -> QuestionnaireRegistryEntry | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload FROM questionnaires WHERE id=%s", (questionnaire_id,)
            ).fetchone()
        return QuestionnaireRegistryEntry.model_validate(row[0]) if row else None

    def upsert_questionnaire(self, entry: QuestionnaireRegistryEntry) -> QuestionnaireRegistryEntry:
        payload = entry.model_dump(mode="json")
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO questionnaires(id, payload) VALUES (%s, %s::jsonb)
                ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload
                """,
                (entry.id, self._psycopg.types.json.Json(payload)),
            )
            conn.commit()
        return entry

    def get_app_settings(self) -> dict[str, Any]:
        with self._conn() as conn:
            row = conn.execute("SELECT payload FROM app_settings WHERE id=1").fetchone()
        return dict(row[0]) if row else {}

    def set_app_settings(self, values: dict[str, Any]) -> dict[str, Any]:
        current = self.get_app_settings()
        current.update(values)
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO app_settings(id, payload) VALUES (1, %s::jsonb)
                ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload
                """,
                (self._psycopg.types.json.Json(current),),
            )
            conn.commit()
        return current

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload FROM conversations WHERE id=%s", (conversation_id,)
            ).fetchone()
        return dict(row[0]) if row else None

    def upsert_conversation(self, conversation: dict[str, Any]) -> dict[str, Any]:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO conversations(id, payload) VALUES (%s, %s::jsonb)
                ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload
                """,
                (conversation["id"], self._psycopg.types.json.Json(conversation)),
            )
            conn.commit()
        return conversation
