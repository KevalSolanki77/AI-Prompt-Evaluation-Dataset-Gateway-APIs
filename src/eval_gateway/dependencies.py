import secrets
from typing import Annotated

from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from eval_gateway.exceptions import APIException
from eval_gateway.core.config import settings

API_ADMIN_KEY = settings.API_ADMIN_KEY.get_secret_value()
API_READONLY_KEY =  settings.API_READONLY_KEY.get_secret_value()

bearer_scheme = HTTPBearer()

TOKEN_ROLES = {
    API_ADMIN_KEY: "admin",
    API_READONLY_KEY: "readonly",
}


def get_current_role(
    creds: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
) -> str:
    for valid_token, role in TOKEN_ROLES.items():
        if secrets.compare_digest(creds.credentials, valid_token):
            return role

    raise APIException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        title="Unauthorized",
        detail="Invalid or missing bearer token.",
    )


def require_admin(role: Annotated[str, Depends(get_current_role)]) -> str:
    if role != "admin":
        raise APIException(
            status_code=status.HTTP_403_FORBIDDEN,
            title="Forbidden",
            detail="Admin privileges are required to modify prompts.",
        )
    return role

