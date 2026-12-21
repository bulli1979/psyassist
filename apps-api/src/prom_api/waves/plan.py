from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field, field_validator

from prom_api.models import CareSetting

if TYPE_CHECKING:
    from prom_api.storage.factory import StorageBundle

CARE_SETTINGS: tuple[CareSetting, ...] = ("stationaer", "tagesklinik_tk", "ambulant")


class WavePlanEntry(BaseModel):
    wave_number: int
    label: str
    description: str = ""
    questionnaire_ids: list[str] = Field(default_factory=list)
    offset_days_from_admission: int | None = None
    offset_days_from_wave_5: int | None = None

    @field_validator("questionnaire_ids")
    @classmethod
    def _unique_ids(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for item in value:
            qid = str(item).strip()
            if not qid or qid in seen:
                continue
            seen.add(qid)
            out.append(qid)
        return out


class WavePlan(BaseModel):
    """Wellenplan einer Aufenthaltsform."""

    version: int = 2
    description: str = ""
    care_setting: CareSetting | None = None
    open_days: int = 4
    waves: list[WavePlanEntry]


class WavePlanBundle(BaseModel):
    version: int = 2
    description: str = ""
    open_days: int = 4
    by_care_setting: dict[str, WavePlan] = Field(default_factory=dict)


class WaveAssignmentUpdate(BaseModel):
    wave_number: int = Field(ge=1, le=20)
    questionnaire_ids: list[str] = Field(default_factory=list)
    offset_days_from_admission: int | None = None
    offset_days_from_wave_5: int | None = None
    label: str | None = None
    description: str | None = None

    @field_validator("questionnaire_ids")
    @classmethod
    def _unique_ids(cls, value: list[str]) -> list[str]:
        return WavePlanEntry._unique_ids(value)


class WavePlanAssignmentPatch(BaseModel):
    """Admin-Update für eine Aufenthaltsform (+ optionale MZ-1-Sync auf alle Settings)."""

    care_setting: CareSetting = "stationaer"
    open_days: int | None = Field(default=None, ge=1, le=30)
    waves: list[WaveAssignmentUpdate]
    sync_wave1_questionnaires: bool = True


def _root_candidates() -> list[Path]:
    here = Path(__file__).resolve()
    return [
        Path.cwd() / "questionnaires",
        here.parents[2] / "questionnaires",
        Path("/app/questionnaires"),
    ]


@lru_cache
def load_wave_plan_bundle_defaults() -> WavePlanBundle:
    for root in _root_candidates():
        path = root / "wave_plan.json"
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            return _parse_bundle(raw)
    raise FileNotFoundError("wave_plan.json nicht gefunden")


@lru_cache
def load_wave_plan_defaults() -> WavePlan:
    """Rückwärtskompatibel: Default = stationär."""
    return plan_for_care_setting(load_wave_plan_bundle_defaults(), "stationaer")


def _parse_bundle(raw: dict[str, Any]) -> WavePlanBundle:
    open_days = int(raw.get("open_days") or 4)
    description = str(raw.get("description") or "")
    version = int(raw.get("version") or 2)
    by_raw = raw.get("by_care_setting")
    by_care: dict[str, WavePlan] = {}
    if isinstance(by_raw, dict) and by_raw:
        for key, value in by_raw.items():
            if not isinstance(value, dict):
                continue
            plan = WavePlan.model_validate(
                {
                    "version": version,
                    "description": description,
                    "care_setting": key,
                    "open_days": int(value.get("open_days") or open_days),
                    "waves": value.get("waves") or [],
                }
            )
            by_care[key] = plan
    else:
        # Legacy v1: flache waves-Liste → stationär (+ Kopie TK), Ambulant nur MZ1
        legacy = WavePlan.model_validate(
            {
                "version": 1,
                "description": description,
                "care_setting": "stationaer",
                "open_days": open_days,
                "waves": raw.get("waves") or [],
            }
        )
        by_care["stationaer"] = legacy
        by_care["tagesklinik_tk"] = legacy.model_copy(
            update={"care_setting": "tagesklinik_tk"}
        )
        mz1 = next((w for w in legacy.waves if w.wave_number == 1), None)
        by_care["ambulant"] = WavePlan(
            version=version,
            description=description,
            care_setting="ambulant",
            open_days=open_days,
            waves=[
                WavePlanEntry(
                    wave_number=1,
                    label="Aufnahme",
                    description=mz1.description if mz1 else "Ambulante Aufnahmebefragung",
                    questionnaire_ids=list(mz1.questionnaire_ids) if mz1 else [],
                    offset_days_from_admission=None,
                )
            ],
        )
    return WavePlanBundle(
        version=version,
        description=description,
        open_days=open_days,
        by_care_setting=by_care,
    )


def plan_for_care_setting(bundle: WavePlanBundle, care_setting: str | None) -> WavePlan:
    key = care_setting if care_setting in bundle.by_care_setting else "stationaer"
    plan = bundle.by_care_setting.get(key) or bundle.by_care_setting["stationaer"]
    return plan.model_copy(update={"care_setting": key})  # type: ignore[arg-type]


def _override_payload_for_setting(plan: WavePlan) -> dict[str, Any]:
    return {
        "open_days": plan.open_days,
        "waves": [
            {
                "wave_number": entry.wave_number,
                "label": entry.label,
                "description": entry.description,
                "questionnaire_ids": list(entry.questionnaire_ids),
                "offset_days_from_admission": entry.offset_days_from_admission,
                "offset_days_from_wave_5": entry.offset_days_from_wave_5,
            }
            for entry in plan.waves
        ],
    }


WAVE_EXCLUDED_QUESTIONNAIRE_IDS = frozenset(
    {
        "emi",
        "sozio",
        "soziogramm",
        "gruppen_sozio_emi",
    }
)


def filter_wave_plan_to_allowed(plan: WavePlan, allowed_questionnaire_ids: set[str]) -> WavePlan:
    return WavePlan(
        version=plan.version,
        description=plan.description,
        care_setting=plan.care_setting,
        open_days=plan.open_days,
        waves=[
            entry.model_copy(
                update={
                    "questionnaire_ids": [
                        qid for qid in entry.questionnaire_ids if qid in allowed_questionnaire_ids
                    ]
                }
            )
            for entry in plan.waves
        ],
    )


def wave_plan_is_stored(storage: StorageBundle) -> bool:
    stored = storage.data.get_app_settings().get("wave_plan")
    return isinstance(stored, dict)


def _migrate_legacy_override(override: dict[str, Any], base: WavePlanBundle) -> dict[str, Any]:
    """Alte flache Overrides → by_care_setting."""
    if isinstance(override.get("by_care_setting"), dict):
        return override
    station = plan_for_care_setting(base, "stationaer")
    merged = merge_wave_plan(station, override)
    amb_mz1 = next((w for w in merged.waves if w.wave_number == 1), None)
    return {
        "version": 2,
        "open_days": merged.open_days,
        "by_care_setting": {
            "stationaer": _override_payload_for_setting(merged),
            "tagesklinik_tk": _override_payload_for_setting(
                merged.model_copy(update={"care_setting": "tagesklinik_tk"})
            ),
            "ambulant": {
                "open_days": merged.open_days,
                "waves": [
                    {
                        "wave_number": 1,
                        "label": "Aufnahme",
                        "description": amb_mz1.description if amb_mz1 else "",
                        "questionnaire_ids": list(amb_mz1.questionnaire_ids) if amb_mz1 else [],
                        "offset_days_from_admission": None,
                        "offset_days_from_wave_5": None,
                    }
                ],
            },
        },
    }


def seed_wave_plan_if_needed(
    storage: StorageBundle,
    *,
    allowed_questionnaire_ids: set[str] | None = None,
) -> WavePlanBundle:
    if wave_plan_is_stored(storage):
        return load_wave_plan_bundle(storage, seed=False)
    base = load_wave_plan_bundle_defaults()
    payload = {
        "version": 2,
        "open_days": base.open_days,
        "by_care_setting": {
            key: _override_payload_for_setting(
                filter_wave_plan_to_allowed(plan, allowed_questionnaire_ids)
                if allowed_questionnaire_ids is not None
                else plan
            )
            for key, plan in base.by_care_setting.items()
        },
    }
    settings = storage.data.get_app_settings()
    settings["wave_plan"] = payload
    storage.data.set_app_settings(settings)
    return merge_wave_plan_bundle(base, payload)


def load_wave_plan_bundle(
    storage: StorageBundle | None = None,
    *,
    seed: bool = True,
    allowed_questionnaire_ids: set[str] | None = None,
) -> WavePlanBundle:
    base = load_wave_plan_bundle_defaults()
    if storage is None:
        bundle = base
    else:
        override = storage.data.get_app_settings().get("wave_plan")
        if not isinstance(override, dict):
            if seed:
                bundle = seed_wave_plan_if_needed(
                    storage,
                    allowed_questionnaire_ids=allowed_questionnaire_ids,
                )
            else:
                bundle = base
        else:
            migrated = _migrate_legacy_override(override, base)
            if migrated is not override:
                settings = storage.data.get_app_settings()
                settings["wave_plan"] = migrated
                storage.data.set_app_settings(settings)
            bundle = merge_wave_plan_bundle(base, migrated)
    if allowed_questionnaire_ids is not None:
        return WavePlanBundle(
            version=bundle.version,
            description=bundle.description,
            open_days=bundle.open_days,
            by_care_setting={
                key: filter_wave_plan_to_allowed(plan, allowed_questionnaire_ids)
                for key, plan in bundle.by_care_setting.items()
            },
        )
    return bundle


def load_wave_plan(
    storage: StorageBundle | None = None,
    *,
    seed: bool = True,
    allowed_questionnaire_ids: set[str] | None = None,
    care_setting: str | None = "stationaer",
) -> WavePlan:
    bundle = load_wave_plan_bundle(
        storage,
        seed=seed,
        allowed_questionnaire_ids=allowed_questionnaire_ids,
    )
    return plan_for_care_setting(bundle, care_setting)


def merge_wave_plan(base: WavePlan, override: dict[str, Any]) -> WavePlan:
    open_days = int(override.get("open_days") or base.open_days)
    by_number = {
        int(w.get("wave_number")): w
        for w in (override.get("waves") or [])
        if isinstance(w, dict) and w.get("wave_number") is not None
    }
    if by_number:
        waves: list[WavePlanEntry] = []
        # Prefer override wave list order/content when it defines the set
        override_waves = override.get("waves") or []
        if override_waves and all(isinstance(w, dict) for w in override_waves):
            base_by = {e.wave_number: e for e in base.waves}
            for item in override_waves:
                num = int(item["wave_number"])
                fallback = base_by.get(num)
                waves.append(
                    WavePlanEntry(
                        wave_number=num,
                        label=str(item.get("label") or (fallback.label if fallback else f"MZ {num}")),
                        description=str(
                            item.get("description")
                            if item.get("description") is not None
                            else (fallback.description if fallback else "")
                        ),
                        questionnaire_ids=list(item.get("questionnaire_ids") or [])
                        if "questionnaire_ids" in item
                        else list(fallback.questionnaire_ids if fallback else []),
                        offset_days_from_admission=(
                            item.get("offset_days_from_admission")
                            if "offset_days_from_admission" in item
                            else (fallback.offset_days_from_admission if fallback else None)
                        ),
                        offset_days_from_wave_5=(
                            item.get("offset_days_from_wave_5")
                            if "offset_days_from_wave_5" in item
                            else (fallback.offset_days_from_wave_5 if fallback else None)
                        ),
                    )
                )
        else:
            for entry in base.waves:
                patch = by_number.get(entry.wave_number)
                if patch is None:
                    waves.append(entry)
                    continue
                updates: dict[str, Any] = {}
                if "questionnaire_ids" in patch and isinstance(patch.get("questionnaire_ids"), list):
                    updates["questionnaire_ids"] = list(patch["questionnaire_ids"])
                if "label" in patch and patch.get("label"):
                    updates["label"] = str(patch["label"])
                if "description" in patch and patch.get("description") is not None:
                    updates["description"] = str(patch.get("description") or "")
                if "offset_days_from_admission" in patch:
                    updates["offset_days_from_admission"] = patch.get("offset_days_from_admission")
                if "offset_days_from_wave_5" in patch:
                    updates["offset_days_from_wave_5"] = patch.get("offset_days_from_wave_5")
                waves.append(entry.model_copy(update=updates) if updates else entry)
    else:
        waves = list(base.waves)
    return WavePlan(
        version=base.version,
        description=base.description,
        care_setting=base.care_setting,
        open_days=open_days,
        waves=waves,
    )


def merge_wave_plan_bundle(base: WavePlanBundle, override: dict[str, Any]) -> WavePlanBundle:
    open_days = int(override.get("open_days") or base.open_days)
    by_override = override.get("by_care_setting") or {}
    by_care: dict[str, WavePlan] = {}
    for key in CARE_SETTINGS:
        base_plan = plan_for_care_setting(base, key)
        patch = by_override.get(key) if isinstance(by_override, dict) else None
        if isinstance(patch, dict):
            by_care[key] = merge_wave_plan(base_plan, patch)
        else:
            by_care[key] = base_plan
    return WavePlanBundle(
        version=int(override.get("version") or base.version),
        description=str(override.get("description") or base.description),
        open_days=open_days,
        by_care_setting=by_care,
    )


def _sync_wave1_questionnaires(bundle_payload: dict[str, Any], wave1_ids: list[str]) -> None:
    by = bundle_payload.get("by_care_setting")
    if not isinstance(by, dict):
        return
    for setting_payload in by.values():
        if not isinstance(setting_payload, dict):
            continue
        waves = setting_payload.get("waves")
        if not isinstance(waves, list):
            continue
        for wave in waves:
            if isinstance(wave, dict) and int(wave.get("wave_number") or 0) == 1:
                wave["questionnaire_ids"] = list(wave1_ids)


def save_wave_plan_assignments(
    storage: StorageBundle,
    patch: WavePlanAssignmentPatch,
    *,
    allowed_questionnaire_ids: set[str],
) -> WavePlan:
    bundle = load_wave_plan_bundle(
        storage,
        seed=True,
        allowed_questionnaire_ids=allowed_questionnaire_ids,
    )
    care = patch.care_setting
    current = plan_for_care_setting(bundle, care)
    open_days = patch.open_days if patch.open_days is not None else current.open_days

    updates = {w.wave_number: w for w in patch.waves}
    blocked = sorted(
        {
            qid
            for item in patch.waves
            for qid in item.questionnaire_ids
            if qid in WAVE_EXCLUDED_QUESTIONNAIRE_IDS
        }
    )
    if blocked:
        raise ValueError(
            "EMI und Soziogramm gehören zur Gruppe und nicht zu einem Messzeitpunkt: "
            + ", ".join(blocked)
        )
    unknown = sorted(
        {
            qid
            for item in patch.waves
            for qid in item.questionnaire_ids
            if qid not in allowed_questionnaire_ids
        }
    )
    if unknown:
        raise ValueError(f"Unbekannte oder inaktive Fragebogen-IDs: {', '.join(unknown)}")

    new_waves: list[dict[str, Any]] = []
    for entry in current.waves:
        upd = updates.get(entry.wave_number)
        if upd is None:
            new_waves.append(
                {
                    "wave_number": entry.wave_number,
                    "label": entry.label,
                    "description": entry.description,
                    "questionnaire_ids": [
                        qid for qid in entry.questionnaire_ids if qid in allowed_questionnaire_ids
                    ],
                    "offset_days_from_admission": entry.offset_days_from_admission,
                    "offset_days_from_wave_5": entry.offset_days_from_wave_5,
                }
            )
            continue
        new_waves.append(
            {
                "wave_number": entry.wave_number,
                "label": upd.label or entry.label,
                "description": (
                    upd.description
                    if upd.description is not None
                    else entry.description
                ),
                "questionnaire_ids": [
                    qid for qid in upd.questionnaire_ids if qid in allowed_questionnaire_ids
                ],
                "offset_days_from_admission": (
                    upd.offset_days_from_admission
                    if upd.offset_days_from_admission is not None
                    or "offset_days_from_admission" in getattr(upd, "model_fields_set", set())
                    else entry.offset_days_from_admission
                ),
                "offset_days_from_wave_5": (
                    upd.offset_days_from_wave_5
                    if upd.offset_days_from_wave_5 is not None
                    or "offset_days_from_wave_5" in getattr(upd, "model_fields_set", set())
                    else entry.offset_days_from_wave_5
                ),
            }
        )

    # Ambulant: nur angegebene Wellen (typisch MZ1)
    if care == "ambulant":
        new_waves = [
            {
                "wave_number": item.wave_number,
                "label": item.label or "Aufnahme",
                "description": item.description or "",
                "questionnaire_ids": [
                    qid for qid in item.questionnaire_ids if qid in allowed_questionnaire_ids
                ],
                "offset_days_from_admission": item.offset_days_from_admission,
                "offset_days_from_wave_5": item.offset_days_from_wave_5,
            }
            for item in patch.waves
        ]

    settings = storage.data.get_app_settings()
    stored = settings.get("wave_plan")
    if not isinstance(stored, dict):
        stored = {
            "version": 2,
            "open_days": bundle.open_days,
            "by_care_setting": {
                key: _override_payload_for_setting(plan)
                for key, plan in bundle.by_care_setting.items()
            },
        }
    else:
        stored = _migrate_legacy_override(stored, bundle)

    by = dict(stored.get("by_care_setting") or {})
    by[care] = {"open_days": open_days, "waves": new_waves}
    stored["by_care_setting"] = by
    stored["open_days"] = open_days
    stored["version"] = 2

    if patch.sync_wave1_questionnaires:
        wave1 = next((w for w in new_waves if int(w["wave_number"]) == 1), None)
        if wave1 is not None:
            _sync_wave1_questionnaires(stored, list(wave1.get("questionnaire_ids") or []))

    settings["wave_plan"] = stored
    storage.data.set_app_settings(settings)
    return load_wave_plan(
        storage,
        seed=False,
        allowed_questionnaire_ids=allowed_questionnaire_ids,
        care_setting=care,
    )


def treatment_code(treatment_number: int, wave_number: int) -> str:
    return f"B{treatment_number}-MZ{wave_number}"
