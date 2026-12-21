from __future__ import annotations

from typing import TYPE_CHECKING

from prom_api.clinic.assignment_params import allowed_assignment_param_ids
from prom_api.models import (
    CareGroup,
    CareGroupCreate,
    CareGroupUpdate,
    Therapist,
    TherapistCreate,
    TherapistUpdate,
    Therapy,
    TherapyCreate,
    TherapyUpdate,
    utcnow,
)

if TYPE_CHECKING:
    from prom_api.storage.factory import StorageBundle


def create_therapy(storage: StorageBundle, body: TherapyCreate) -> Therapy:
    name = body.name.strip()
    if not name:
        raise ValueError("Name darf nicht leer sein")
    therapy = Therapy(name=name)
    return storage.data.upsert_therapy(therapy)


def update_therapy(storage: StorageBundle, therapy_id: str, body: TherapyUpdate) -> Therapy:
    therapy = storage.data.get_therapy(therapy_id)
    if not therapy:
        raise LookupError("Therapie nicht gefunden")
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        name = str(data["name"]).strip()
        if not name:
            raise ValueError("Name darf nicht leer sein")
        data["name"] = name
    updated = therapy.model_copy(update=data)
    updated.updated_at = utcnow()
    return storage.data.upsert_therapy(updated)


def delete_therapy(storage: StorageBundle, therapy_id: str) -> None:
    if not storage.data.delete_therapy(therapy_id):
        raise LookupError("Therapie nicht gefunden")
    # Referenzen in Gruppen bereinigen
    for group in storage.data.list_groups():
        if therapy_id not in group.therapy_ids:
            continue
        group.therapy_ids = [tid for tid in group.therapy_ids if tid != therapy_id]
        group.updated_at = utcnow()
        storage.data.upsert_group(group)


def _validate_group_refs(
    storage: StorageBundle,
    *,
    therapy_ids: list[str],
    assignment_params: list[str],
) -> None:
    known_therapies = {t.id for t in storage.data.list_therapies()}
    unknown_t = sorted({tid for tid in therapy_ids if tid not in known_therapies})
    if unknown_t:
        raise ValueError(f"Unbekannte Therapie-IDs: {', '.join(unknown_t)}")
    allowed = allowed_assignment_param_ids()
    unknown_p = sorted({pid for pid in assignment_params if pid not in allowed})
    if unknown_p:
        raise ValueError(f"Unbekannte Zuweisungsparameter: {', '.join(unknown_p)}")


def create_group(storage: StorageBundle, body: CareGroupCreate) -> CareGroup:
    name = body.name.strip()
    if not name:
        raise ValueError("Name darf nicht leer sein")
    _validate_group_refs(
        storage,
        therapy_ids=body.therapy_ids,
        assignment_params=body.assignment_params,
    )
    known_therapists = {t.id for t in storage.data.list_therapists()}
    unknown_therapists = sorted({tid for tid in body.therapist_ids if tid not in known_therapists})
    if unknown_therapists:
        raise ValueError(f"Unbekannte Therapeuten-IDs: {', '.join(unknown_therapists)}")
    group = CareGroup(
        name=name,
        care_setting=body.care_setting,
        therapy_ids=list(dict.fromkeys(body.therapy_ids)),
        therapist_ids=list(dict.fromkeys(body.therapist_ids)),
        assignment_params=list(dict.fromkeys(body.assignment_params)),
    )
    return storage.data.upsert_group(group)


def update_group(storage: StorageBundle, group_id: str, body: CareGroupUpdate) -> CareGroup:
    group = storage.data.get_group(group_id)
    if not group:
        raise LookupError("Gruppe nicht gefunden")
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        name = str(data["name"]).strip()
        if not name:
            raise ValueError("Name darf nicht leer sein")
        data["name"] = name
    therapy_ids = data.get("therapy_ids", group.therapy_ids)
    assignment_params = data.get("assignment_params", group.assignment_params)
    _validate_group_refs(
        storage,
        therapy_ids=list(therapy_ids or []),
        assignment_params=list(assignment_params or []),
    )
    if "therapy_ids" in data and data["therapy_ids"] is not None:
        data["therapy_ids"] = list(dict.fromkeys(data["therapy_ids"]))
    if "assignment_params" in data and data["assignment_params"] is not None:
        data["assignment_params"] = list(dict.fromkeys(data["assignment_params"]))
    if "therapist_ids" in data and data["therapist_ids"] is not None:
        known_therapists = {t.id for t in storage.data.list_therapists()}
        unknown = sorted({tid for tid in data["therapist_ids"] if tid not in known_therapists})
        if unknown:
            raise ValueError(f"Unbekannte Therapeuten-IDs: {', '.join(unknown)}")
        data["therapist_ids"] = list(dict.fromkeys(data["therapist_ids"]))
    updated = group.model_copy(update=data)
    updated.updated_at = utcnow()
    return storage.data.upsert_group(updated)


def delete_group(storage: StorageBundle, group_id: str) -> None:
    if not storage.data.delete_group(group_id):
        raise LookupError("Gruppe nicht gefunden")


def create_therapist(storage: StorageBundle, body: TherapistCreate) -> Therapist:
    name = body.name.strip()
    if not name:
        raise ValueError("Name darf nicht leer sein")
    therapist = Therapist(name=name)
    return storage.data.upsert_therapist(therapist)


def update_therapist(storage: StorageBundle, therapist_id: str, body: TherapistUpdate) -> Therapist:
    therapist = storage.data.get_therapist(therapist_id)
    if not therapist:
        raise LookupError("Therapeut nicht gefunden")
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        name = str(data["name"]).strip()
        if not name:
            raise ValueError("Name darf nicht leer sein")
        data["name"] = name
    updated = therapist.model_copy(update=data)
    updated.updated_at = utcnow()
    return storage.data.upsert_therapist(updated)


def delete_therapist(storage: StorageBundle, therapist_id: str) -> None:
    if not storage.data.delete_therapist(therapist_id):
        raise LookupError("Therapeut nicht gefunden")
