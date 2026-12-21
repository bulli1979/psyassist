"""Excel-Export aller Befragungen: ein Tabellenblatt je Messzeitpunkt, anonymisiert."""

from __future__ import annotations

import secrets
from typing import Any

from prom_api.clinic.norms_demographics import patient_age_for_norms, session_norms_inputs
from prom_api.clinic.xlsx_writer import build_xlsx
from prom_api.models import Patient, SurveySession
from prom_api.questionnaires.loader import list_questionnaires, resolve_questionnaire_definition
from prom_api.storage import StorageBundle

_MAPPING_KEY = "anonymous_export_ids"
_LEGACY_QID = "limesurvey_import"
_LEGACY_TITLE = "LimeSurvey-Import"

_KNOWN_SCORES = {
    "pds_icd11": {"pds_sum"},
    "lpfs_bf": {"lpfs_sum", "lpfs_self", "lpfs_interpersonal"},
}


def _legacy_wave_number(session: SurveySession) -> int:
    raw = (session.answers or {}).get("Messzeitpunkt")
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return 1


def anonymous_ids(storage: StorageBundle) -> dict[str, int]:
    """Zufällige, stabile Zuordnung Patient → anonyme Nummer 1..n.

    Die Zuordnung wird gespeichert, damit dieselbe Person bei jedem Download und
    in jedem Messzeitpunkt dieselbe Nummer behält.
    """
    settings = storage.data.get_app_settings()
    stored = settings.get(_MAPPING_KEY)
    mapping: dict[str, int] = {}
    if isinstance(stored, dict):
        for key, value in stored.items():
            if isinstance(value, int) and value > 0:
                mapping[str(key)] = value

    patients = storage.data.list_patients()
    missing = [p.id for p in patients if p.id not in mapping]
    if missing:
        used = set(mapping.values())
        free = [n for n in range(1, len(patients) + len(used) + 1) if n not in used]
        rng = secrets.SystemRandom()
        rng.shuffle(missing)
        rng.shuffle(free)
        for patient_id, number in zip(missing, free, strict=False):
            mapping[patient_id] = number
        settings[_MAPPING_KEY] = mapping
        storage.data.set_app_settings(settings)
    return mapping


def _questionnaire_order() -> list[tuple[str, str]]:
    order: list[tuple[str, str]] = []
    for entry in list_questionnaires(active_only=False):
        qid = str(entry.get("id") or "")
        if qid:
            order.append((qid, str(entry.get("short_title") or entry.get("title") or qid)))
    return order


def _answer_value(raw: Any) -> Any:
    if isinstance(raw, dict):
        if "value" in raw:
            raw = raw.get("value")
        elif "label" in raw:
            raw = raw.get("label")
    if isinstance(raw, list):
        return ", ".join(str(_answer_value(item)) for item in raw if item not in (None, ""))
    if isinstance(raw, dict):
        return "; ".join(f"{k}: {_answer_value(v)}" for k, v in raw.items())
    return raw


def _flatten_scores(metrics: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    scores = (metrics or {}).get("scores") or {}
    if isinstance(scores, dict):
        for key, value in scores.items():
            if isinstance(value, bool) or isinstance(value, int | float | str):
                out[str(key)] = value

    addiction = (metrics or {}).get("addiction_free_text")
    if isinstance(addiction, dict):
        matches = addiction.get("matches") or []
        labels = [
            str(m.get("label_de") or m.get("id") or "")
            for m in matches
            if isinstance(m, dict)
        ]
        labels = [label for label in labels if label]
        if labels:
            out["medien_abgleich"] = ", ".join(labels)
        elif addiction.get("low_risk_only"):
            out["medien_abgleich"] = "kein suchtspezifischer Treffer"
        elif str(addiction.get("raw_text") or "").strip():
            out["medien_abgleich"] = "kein Treffer"
    return out


def _columns_for_questionnaires(
    questionnaires: list[tuple[str, str]],
    extra_items: dict[str, set[str]],
    score_keys: dict[str, set[str]],
) -> tuple[list[tuple[str, str, str, str]], dict[str, dict[str, str]]]:
    """Spalten (qid, art, key, überschrift) und Antworttexte je Item."""
    columns: list[tuple[str, str, str, str]] = []
    labels_by_qid: dict[str, dict[str, str]] = {}
    for qid, title in questionnaires:
        try:
            definition = resolve_questionnaire_definition(qid)
            items = definition.items
        except Exception:  # noqa: BLE001
            items = []
        known: set[str] = set()
        option_labels: dict[str, str] = {}
        labels_by_qid[qid] = option_labels
        for item in items:
            known.add(item.id)
            label = " ".join((item.label or item.id).split())
            columns.append((qid, "item", item.id, f"{title} · {item.id}: {label}"))
            if item.options:
                option_labels[item.id] = " | ".join(
                    f"{opt.value} = {opt.label}" for opt in item.options
                )
        for key in sorted(extra_items.get(qid, set()) - known):
            columns.append((qid, "item", key, f"{title} · {key}"))
        for key in sorted(score_keys.get(qid, set())):
            columns.append((qid, "score", key, f"{title} · Auswertung: {key}"))
    return columns, labels_by_qid


def build_survey_workbook(storage: StorageBundle, patients: list[Patient]) -> bytes:
    mapping = anonymous_ids(storage)
    questionnaires = _questionnaire_order()
    known_qids = {qid for qid, _ in questionnaires}

    # (patient, treatment, wave) -> sessions
    grouped: dict[tuple[str, int, int], list[SurveySession]] = {}
    patient_by_id = {p.id: p for p in patients}
    extra_qids: set[str] = set()
    extra_items: dict[str, set[str]] = {}
    score_keys: dict[str, set[str]] = {}

    for patient in patients:
        waves = {wave.id: wave for wave in storage.data.list_waves_for_patient(patient.id)}
        for session in storage.data.list_surveys_for_patient(patient.id):
            if session.status != "completed":
                continue
            wave = waves.get(session.wave_id or "")
            treatment = int(getattr(wave, "treatment_number", 1) or 1) if wave else 1
            wave_number = int(wave.wave_number) if wave else _legacy_wave_number(session)
            qid = (session.questionnaire_id or "").casefold()
            if not qid:
                qid = _LEGACY_QID
                session = session.model_copy(update={"questionnaire_id": qid})
            grouped.setdefault((patient.id, treatment, wave_number), []).append(session)
            if qid and qid not in known_qids:
                extra_qids.add(qid)
            if qid:
                extra_items.setdefault(qid, set()).update(str(k) for k in (session.answers or {}))
                score_keys.setdefault(qid, set()).update(_flatten_scores(session.metrics))

    for qid in sorted(extra_qids):
        questionnaires.append((qid, _LEGACY_TITLE if qid == _LEGACY_QID else qid))
    for qid, keys in _KNOWN_SCORES.items():
        score_keys.setdefault(qid, set()).update(keys)

    columns, _ = _columns_for_questionnaires(questionnaires, extra_items, score_keys)

    sheet_keys = sorted({(treatment, wave) for (_, treatment, wave) in grouped})
    if not sheet_keys:
        sheet_keys = [(1, 1)]
    multiple_treatments = len({treatment for treatment, _ in sheet_keys}) > 1

    header_group = ["", "", ""]
    header_label = ["Anonyme Patientennummer", "Behandlung", "Alter zum Messzeitpunkt"]
    titles = dict(questionnaires)
    for qid, kind, key, heading in columns:
        header_group.append(titles.get(qid, qid) + (" · Auswertung" if kind == "score" else ""))
        header_label.append(heading)

    sheets: list[tuple[str, list[list[object]], int]] = []
    for treatment, wave_number in sheet_keys:
        rows: list[list[object]] = [header_group, header_label]
        # Alle ausgewählten Patienten auf jedem Blatt, damit die anonyme Nummer
        # über alle Messzeitpunkte hinweg nachvollziehbar bleibt.
        entries = [
            (patient.id, treatment, grouped.get((patient.id, treatment, wave_number), []))
            for patient in patients
        ]
        entries.sort(key=lambda item: mapping.get(item[0], 10**9))
        for pid, tx, sessions in entries:
            patient = patient_by_id[pid]
            by_qid: dict[str, SurveySession] = {}
            for session in sessions:
                qid = (session.questionnaire_id or "").casefold()
                if not qid:
                    continue
                previous = by_qid.get(qid)
                if previous is None:
                    by_qid[qid] = session
                elif qid == _LEGACY_QID:
                    merged = dict(previous.answers or {})
                    merged.update(
                        {k: v for k, v in (session.answers or {}).items() if v not in (None, "")}
                    )
                    by_qid[qid] = previous.model_copy(update={"answers": merged})
                elif (session.completed_at or session.updated_at) >= (
                    previous.completed_at or previous.updated_at
                ):
                    by_qid[qid] = session

            ages = [s.respondent_age for s in sessions if s.respondent_age is not None]
            if ages:
                age: int | None = ages[0]
            elif sessions:
                _, age = session_norms_inputs(sessions[0], patient)
            else:
                age = patient_age_for_norms(patient)

            row: list[object] = [mapping.get(pid), tx, age]
            scores_by_qid = {qid: _flatten_scores(session.metrics) for qid, session in by_qid.items()}
            for qid, kind, key, _heading in columns:
                session = by_qid.get(qid)
                if session is None:
                    row.append(None)
                elif kind == "item":
                    row.append(_answer_value((session.answers or {}).get(key)))
                else:
                    row.append(scores_by_qid.get(qid, {}).get(key))
            rows.append(row)

        name = f"MZ{wave_number}" if not multiple_treatments else f"B{treatment}-MZ{wave_number}"
        sheets.append((name, rows, 2))

    legend = [
        ["Hinweis", "Erläuterung"],
        [
            "Anonymisierung",
            "Die anonyme Patientennummer ist zufällig vergeben und bleibt für dieselbe Person "
            "in allen Messzeitpunkten und bei späteren Downloads gleich. "
            "Echte Patientennummern, Namen und Geburtsdaten sind nicht enthalten.",
        ],
        [
            "Aufbau",
            "Jedes Tabellenblatt entspricht einem Messzeitpunkt. Eine Zeile ist eine Person. "
            "Die Spalten enthalten alle Fragen aller Fragebögen und danach die errechneten Werte.",
        ],
        [
            "Alter",
            "Alter zum Messzeitpunkt, wie es bei der Auswertung gespeichert wurde.",
        ],
    ]
    sheets.append(("Hinweise", legend, 1))
    return build_xlsx(sheets)
