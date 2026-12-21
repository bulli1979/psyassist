"""DB-Registry für Fragebögen (id → JSON-Dateiname); Seed/Sync aus index.json."""

from __future__ import annotations

from typing import TYPE_CHECKING

from prom_api.models import QuestionnaireRegistryEntry, QuestionnaireRegistryUpdate, utcnow
from prom_api.questionnaires.loader import load_index

if TYPE_CHECKING:
    from prom_api.storage.factory import StorageBundle

_INDEX_SYNC_KEY = "questionnaires_index_version"


def seed_questionnaires_if_needed(storage: StorageBundle) -> list[QuestionnaireRegistryEntry]:
    """Fehlende Einträge anlegen; bei neuer index.json-Version Status/Titel/Datei syncen.

    Admin-PATCH (z. B. status) bleibt erhalten, bis die Index-Version erhöht wird.
    """
    index = load_index()
    settings = storage.data.get_app_settings()
    existing = {row.id: row for row in storage.data.list_questionnaires()}
    now = utcnow()
    synced_version = settings.get(_INDEX_SYNC_KEY)
    force_sync = synced_version != index.version

    for entry in index.questionnaires:
        current = existing.get(entry.id)
        if current is None:
            row = QuestionnaireRegistryEntry(
                id=entry.id,
                title=entry.title,
                file=entry.file,
                status=entry.status,
                is_default=entry.id == index.default_questionnaire_id,
            )
            storage.data.upsert_questionnaire(row)
            existing[entry.id] = row
            continue

        if not force_sync:
            continue

        updated = current.model_copy(
            update={
                "title": entry.title,
                "file": entry.file,
                "status": entry.status,
                "updated_at": now,
            }
        )
        storage.data.upsert_questionnaire(updated)
        existing[entry.id] = updated

    settings_dirty = False
    if force_sync:
        settings["default_questionnaire_id"] = index.default_questionnaire_id
        settings[_INDEX_SYNC_KEY] = index.version
        settings_dirty = True
    else:
        if not settings.get("default_questionnaire_id"):
            settings["default_questionnaire_id"] = index.default_questionnaire_id
            settings_dirty = True
        if settings.get(_INDEX_SYNC_KEY) != index.version:
            settings[_INDEX_SYNC_KEY] = index.version
            settings_dirty = True
    if settings_dirty:
        storage.data.set_app_settings(settings)

    return list(existing.values())


def list_registry_questionnaires(
    storage: StorageBundle,
    *,
    active_only: bool = True,
) -> list[dict]:
    rows = seed_questionnaires_if_needed(storage)
    settings = storage.data.get_app_settings()
    default_id = settings.get("default_questionnaire_id")
    out: list[dict] = []
    for entry in sorted(rows, key=lambda e: e.id):
        if active_only and entry.status != "active":
            continue
        payload = entry.model_dump(mode="json")
        payload["is_default"] = bool(entry.is_default or entry.id == default_id)
        out.append(payload)
    return out


def get_registry_entry(
    storage: StorageBundle, questionnaire_id: str
) -> QuestionnaireRegistryEntry | None:
    seed_questionnaires_if_needed(storage)
    return storage.data.get_questionnaire(questionnaire_id)


def default_questionnaire_id(storage: StorageBundle) -> str:
    seed_questionnaires_if_needed(storage)
    settings = storage.data.get_app_settings()
    configured = settings.get("default_questionnaire_id")
    if isinstance(configured, str) and configured:
        return configured
    for entry in storage.data.list_questionnaires():
        if entry.is_default:
            return entry.id
    rows = storage.data.list_questionnaires()
    if rows:
        return rows[0].id
    return load_index().default_questionnaire_id


def update_registry_entry(
    storage: StorageBundle,
    questionnaire_id: str,
    patch: QuestionnaireRegistryUpdate,
) -> QuestionnaireRegistryEntry:
    seed_questionnaires_if_needed(storage)
    current = storage.data.get_questionnaire(questionnaire_id)
    if current is None:
        raise KeyError(f"Unbekannter Fragebogen: {questionnaire_id}")
    data = patch.model_dump(exclude_unset=True)
    if "file" in data and data["file"] is not None:
        file_name = str(data["file"]).strip()
        if "/" in file_name or "\\" in file_name or file_name.startswith("."):
            raise ValueError("Ungültiger Dateiname")
        data["file"] = file_name
    updated = current.model_copy(update={**data, "updated_at": utcnow()})
    if patch.is_default is True:
        for other in storage.data.list_questionnaires():
            if other.id != questionnaire_id and other.is_default:
                storage.data.upsert_questionnaire(
                    other.model_copy(update={"is_default": False, "updated_at": utcnow()})
                )
        settings = storage.data.get_app_settings()
        settings["default_questionnaire_id"] = questionnaire_id
        storage.data.set_app_settings(settings)
    return storage.data.upsert_questionnaire(updated)


def entry_as_public_dict(
    entry: QuestionnaireRegistryEntry, *, default_id: str | None = None
) -> dict:
    payload = entry.model_dump(mode="json")
    payload["is_default"] = bool(entry.is_default or (default_id and entry.id == default_id))
    return payload
