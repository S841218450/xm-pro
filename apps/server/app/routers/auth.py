from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import create_access_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
async def login(body: LoginRequest, response: Response) -> dict[str, str]:
    settings = get_settings()
    if body.username != settings.admin_username or not verify_password(
        body.password, _seeded_admin_hash()
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")

    token = create_access_token(
        subject=body.username,
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
        expire_minutes=settings.jwt_expire_minutes,
    )
    response.set_cookie(
        key="xm_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=settings.jwt_expire_minutes * 60,
    )
    return {"access_token": token, "token_type": "bearer"}


def _seeded_admin_hash() -> str:
    from app.core.security import hash_password

    settings = get_settings()
    return hash_password(settings.admin_password)
