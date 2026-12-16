from secrets import compare_digest

from fastapi import Header, HTTPException, Request, status


def verify_api_key(
    request: Request,
    api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    expected_key = request.app.state.settings.api_key

    if not api_key or not compare_digest(api_key.encode(), expected_key.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
