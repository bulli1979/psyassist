from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from prom_api.config import Settings, get_settings
from prom_api.entra import extract_roles, get_entra_validator

bearer = HTTPBearer(auto_error=False)


@dataclass
class Principal:
    sub: str
    roles: list[str]
    raw: dict


def decode_principal(
    credentials: HTTPAuthorizationCredentials | None,
    settings: Settings,
) -> Principal:
    """Immer Anmeldung erforderlich.

    - msal (Default): Microsoft Entra JWKS + RBAC
    - insecure: nur explizit für Lab/Tests (Signatur aus) — nie in Prod-Pipelines
    """
    mode = settings.auth_mode

    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )

    token = credentials.credentials

    if mode == "insecure":
        try:
            payload = jwt.decode(token, options={"verify_signature": False})
        except Exception as e:
            raise HTTPException(status_code=401, detail=f"Invalid token: {e}") from e
        return Principal(
            sub=str(payload.get("sub", "unknown")),
            roles=extract_roles(payload),
            raw=payload,
        )

    # Default und einzige produktive Variante: Microsoft Entra
    # (auch lokaler Dev-Tenant — gleiche Codepfade wie Prod)
    if mode in {"msal", "dev"}:
        # "dev" als Alias für msal belassen (Config-Kompatibilität), kein Auth-Bypass
        try:
            validator = get_entra_validator(settings.auth)
            payload = validator.validate(token)
        except ValueError as e:
            raise HTTPException(status_code=500, detail=str(e)) from e
        except jwt.PyJWTError as e:
            raise HTTPException(status_code=401, detail=f"Invalid token: {e}") from e
        except Exception as e:
            raise HTTPException(
                status_code=401,
                detail=f"Token validation failed: {e}",
            ) from e

        return Principal(
            sub=str(payload.get("sub") or payload.get("oid") or "unknown"),
            roles=extract_roles(payload),
            raw=payload,
        )

    raise HTTPException(
        status_code=500,
        detail=f"Unbekannter AUTH_MODE={mode!r} (erlaubt: msal|insecure)",
    )


def get_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> Principal:
    return decode_principal(credentials, settings)


def require_roles(*needed: str) -> Callable:
    def dep(principal: Principal = Depends(get_principal)):
        if not any(r in principal.roles for r in needed):
            raise HTTPException(
                status_code=403,
                detail=f"Requires one of roles: {needed}",
            )
        return principal

    return dep


def optional_principal(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> Principal | None:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=auth[7:])
    return decode_principal(creds, settings)
