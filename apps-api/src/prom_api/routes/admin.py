from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from prom_api.auth import Principal, require_roles
from prom_api.clinic.assignment_params import list_assignment_params
from prom_api.clinic.diagnoses import diagnosis_catalog
from prom_api.clinic.catalog_service import (
    create_group,
    create_therapist,
    create_therapy,
    delete_group,
    delete_therapist,
    delete_therapy,
    update_group,
    update_therapist,
    update_therapy,
)
from prom_api.clinic.emi_service import (
    create_emi_session,
    emi_session_summary,
    get_emi_session,
    list_emi_sessions_for_group,
    save_emi_scores,
    list_group_members,
)
from prom_api.clinic.socio_service import (
    create_socio_session,
    get_socio_session,
    list_socio_roster,
    list_socio_sessions_for_group,
    save_socio_sheets,
    socio_session_summary,
)
from prom_api.deps import get_storage
from prom_api.models import (
    CareGroupCreate,
    CareGroupUpdate,
    EmiScoresUpdate,
    EmiSessionCreate,
    SocioSessionCreate,
    SocioSheetsUpdate,
    QuestionnaireRegistryUpdate,
    TherapistCreate,
    TherapistUpdate,
    TherapyCreate,
    TherapyUpdate,
)
from prom_api.questionnaires.registry import (
    list_registry_questionnaires,
    update_registry_entry,
)
from prom_api.storage import StorageBundle
from prom_api.models import CareSetting
from prom_api.waves.plan import (
    WAVE_EXCLUDED_QUESTIONNAIRE_IDS,
    WavePlanAssignmentPatch,
    load_wave_plan,
    load_wave_plan_bundle,
    save_wave_plan_assignments,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/wave-plan")
def get_wave_plan(
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    care_setting: CareSetting = Query("stationaer"),
):
    """Wellenplan je Aufenthaltsform. MZ-1-Fragebögen sind über Settings synchron."""
    questionnaires = [
        q
        for q in list_registry_questionnaires(storage, active_only=True)
        if q["id"] not in WAVE_EXCLUDED_QUESTIONNAIRE_IDS
    ]
    allowed = {q["id"] for q in questionnaires}
    had_store = isinstance(storage.data.get_app_settings().get("wave_plan"), dict)
    bundle = load_wave_plan_bundle(storage, seed=True, allowed_questionnaire_ids=allowed)
    plan = load_wave_plan(
        storage,
        seed=False,
        allowed_questionnaire_ids=allowed,
        care_setting=care_setting,
    )
    return {
        "plan": plan.model_dump(mode="json"),
        "bundle": {
            key: value.model_dump(mode="json") for key, value in bundle.by_care_setting.items()
        },
        "care_setting": care_setting,
        "questionnaires": questionnaires,
        "source": "override" if had_store else "seed",
        "assignable_status": "active",
    }


@router.put("/wave-plan")
def put_wave_plan(
    body: WavePlanAssignmentPatch,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    """Zuordnung Fragebögen/Tage → Wellen einer Aufenthaltsform speichern."""
    if not body.waves:
        raise HTTPException(400, "waves darf nicht leer sein")
    questionnaires = [
        q
        for q in list_registry_questionnaires(storage, active_only=True)
        if q["id"] not in WAVE_EXCLUDED_QUESTIONNAIRE_IDS
    ]
    allowed = {q["id"] for q in questionnaires}
    try:
        plan = save_wave_plan_assignments(
            storage,
            body,
            allowed_questionnaire_ids=allowed,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    bundle = load_wave_plan_bundle(storage, seed=False, allowed_questionnaire_ids=allowed)
    return {
        "plan": plan.model_dump(mode="json"),
        "bundle": {
            key: value.model_dump(mode="json") for key, value in bundle.by_care_setting.items()
        },
        "care_setting": body.care_setting,
        "questionnaires": questionnaires,
        "source": "override",
        "assignable_status": "active",
    }


@router.get("/questionnaires")
def get_admin_questionnaires(
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    include_drafts: bool = Query(False),
):
    """Registry-Metadaten (inkl. Drafts wenn include_drafts)."""
    return {
        "items": list_registry_questionnaires(storage, active_only=not include_drafts),
    }


@router.patch("/questionnaires/{questionnaire_id}")
def patch_questionnaire(
    questionnaire_id: str,
    body: QuestionnaireRegistryUpdate,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    """Metadaten/Status/Dateiname — kein Item-Editor."""
    try:
        entry = update_registry_entry(storage, questionnaire_id, body)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return entry.model_dump(mode="json")


@router.get("/assignment-params")
def get_assignment_params(
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
):
    return {"items": list_assignment_params()}


@router.get("/diagnosis-catalog")
def get_diagnosis_catalog(
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
):
    # Originalschreibweisen aus Datei für Anzeige; Vergleich casefold serverseitig
    from pathlib import Path
    import json

    for root in [
        Path.cwd() / "questionnaires",
        Path(__file__).resolve().parents[2] / "questionnaires",
        Path("/app/questionnaires"),
    ]:
        path = root / "diagnosis_catalog.json"
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            return {"items": list(raw.get("entries") or [])}
    return {"items": sorted(diagnosis_catalog())}


@router.get("/therapies")
def get_therapies(
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    items = sorted(storage.data.list_therapies(), key=lambda t: t.name.casefold())
    return {"items": [t.model_dump(mode="json") for t in items]}


@router.post("/therapies", status_code=201)
def post_therapy(
    body: TherapyCreate,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        therapy = create_therapy(storage, body)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return therapy.model_dump(mode="json")


@router.patch("/therapies/{therapy_id}")
def patch_therapy(
    therapy_id: str,
    body: TherapyUpdate,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        therapy = update_therapy(storage, therapy_id, body)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return therapy.model_dump(mode="json")


@router.delete("/therapies/{therapy_id}", status_code=204)
def remove_therapy(
    therapy_id: str,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        delete_therapy(storage, therapy_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/groups")
def get_groups(
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    items = sorted(storage.data.list_groups(), key=lambda g: g.name.casefold())
    return {"items": [g.model_dump(mode="json") for g in items]}


@router.post("/groups", status_code=201)
def post_group(
    body: CareGroupCreate,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        group = create_group(storage, body)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return group.model_dump(mode="json")


@router.patch("/groups/{group_id}")
def patch_group(
    group_id: str,
    body: CareGroupUpdate,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        group = update_group(storage, group_id, body)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return group.model_dump(mode="json")


@router.delete("/groups/{group_id}", status_code=204)
def remove_group(
    group_id: str,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        delete_group(storage, group_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/therapists")
def get_therapists(
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    items = sorted(storage.data.list_therapists(), key=lambda t: t.name.casefold())
    return {"items": [t.model_dump(mode="json") for t in items]}


@router.post("/therapists", status_code=201)
def post_therapist(
    body: TherapistCreate,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        therapist = create_therapist(storage, body)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return therapist.model_dump(mode="json")


@router.patch("/therapists/{therapist_id}")
def patch_therapist(
    therapist_id: str,
    body: TherapistUpdate,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        therapist = update_therapist(storage, therapist_id, body)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return therapist.model_dump(mode="json")


@router.delete("/therapists/{therapist_id}", status_code=204)
def remove_therapist(
    therapist_id: str,
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        delete_therapist(storage, therapist_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/groups/{group_id}/emi")
def get_group_emi_context(
    group_id: str,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    group = storage.data.get_group(group_id)
    if not group:
        raise HTTPException(404, "Gruppe nicht gefunden")
    therapies = storage.data.list_therapies()
    therapy_by_id = {t.id: t for t in therapies}
    group_therapies = [
        therapy_by_id[tid].model_dump(mode="json")
        for tid in group.therapy_ids
        if tid in therapy_by_id
    ]
    sessions = [emi_session_summary(s) for s in list_emi_sessions_for_group(storage, group_id)]
    return {
        "group": group.model_dump(mode="json"),
        "therapies": group_therapies,
        "all_therapies": [
            t.model_dump(mode="json") for t in sorted(therapies, key=lambda x: x.name.casefold())
        ],
        "members": list_group_members(storage, group_id),
        "sessions": sessions,
    }


@router.post("/groups/{group_id}/emi-sessions", status_code=201)
def post_group_emi_session(
    group_id: str,
    body: EmiSessionCreate,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        session = create_emi_session(storage, group_id, body)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return emi_session_summary(session)


@router.put("/emi-sessions/{session_id}/scores")
def put_emi_scores(
    session_id: str,
    body: EmiScoresUpdate,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        session = save_emi_scores(storage, session_id, body.scores)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return emi_session_summary(session)


@router.get("/emi-sessions/{session_id}")
def get_emi_session_detail(
    session_id: str,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        session = get_emi_session(storage, session_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    return emi_session_summary(session)


@router.get("/groups/{group_id}/sozio")
def get_group_socio_context(
    group_id: str,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    group = storage.data.get_group(group_id)
    if not group:
        raise HTTPException(404, "Gruppe nicht gefunden")
    therapies = storage.data.list_therapies()
    therapy_by_id = {therapy.id: therapy for therapy in therapies}
    group_therapies = [
        therapy_by_id[therapy_id].model_dump(mode="json")
        for therapy_id in group.therapy_ids
        if therapy_id in therapy_by_id
    ]
    sessions = [
        socio_session_summary(session)
        for session in list_socio_sessions_for_group(storage, group_id)
    ]
    return {
        "group": group.model_dump(mode="json"),
        "therapies": group_therapies,
        "all_therapies": [
            therapy.model_dump(mode="json")
            for therapy in sorted(therapies, key=lambda item: item.name.casefold())
        ],
        "rows": list_socio_roster(storage, group_id),
        "sessions": sessions,
    }


@router.post("/groups/{group_id}/sozio-sessions", status_code=201)
def post_group_socio_session(
    group_id: str,
    body: SocioSessionCreate,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        session = create_socio_session(storage, group_id, body)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return socio_session_summary(session)


@router.put("/sozio-sessions/{session_id}/sheets")
def put_socio_sheets(
    session_id: str,
    body: SocioSheetsUpdate,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        session = save_socio_sheets(storage, session_id, body.rows)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return socio_session_summary(session)


@router.get("/sozio-sessions/{session_id}")
def get_socio_session_detail(
    session_id: str,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    try:
        session = get_socio_session(storage, session_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    return socio_session_summary(session)
