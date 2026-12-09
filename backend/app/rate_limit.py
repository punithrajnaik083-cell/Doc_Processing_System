from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.auth import decode_access_token


def get_user_or_ip(request: Request) -> str:
    """
    Use the authenticated user's ID as the rate-limit key.

    For unauthenticated or invalid tokens, fall back to client IP.
    """

    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")

    if scheme.lower() == "bearer" and token.strip():
        payload = decode_access_token(token.strip())

        if payload:
            user_id = payload.get("sub")

            if isinstance(user_id, str) and user_id.strip():
                return f"user:{user_id.strip()}"

    return f"ip:{get_remote_address(request)}"


limiter = Limiter(
    key_func=get_user_or_ip,
    default_limits=["120/minute"],
    headers_enabled=True,
)