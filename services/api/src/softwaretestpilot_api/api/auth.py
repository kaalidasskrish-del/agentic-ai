from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from softwaretestpilot_api.api.deps import get_current_user, get_db_session, get_optional_user
from softwaretestpilot_api.api.schemas import LoginRequest, RegisterRequest, UserPublic
from softwaretestpilot_api.application import auth_service
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.infrastructure.models.entities import User

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, settings: ApiSettings, token: str) -> None:
    max_age = settings.session_ttl_hours * 3600
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )


def _clear_session_cookie(response: Response, settings: ApiSettings) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )


@router.post("/register", response_model=UserPublic, status_code=201)
async def register(
    body: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
) -> UserPublic:
    user = await auth_service.register_user(
        db,
        email=body.email,
        password=body.password,
        display_name=body.display_name,
    )
    token, _ = await auth_service.create_session(db, settings, user_id=user.id)
    _set_session_cookie(response, settings, token)
    return UserPublic.model_validate(user)


@router.post("/login", response_model=UserPublic)
async def login(
    body: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
) -> UserPublic:
    user = await auth_service.authenticate_user(db, email=body.email, password=body.password)
    token, _ = await auth_service.create_session(db, settings, user_id=user.id)
    _set_session_cookie(response, settings, token)
    return UserPublic.model_validate(user)


@router.post("/logout", status_code=204)
async def logout(
    response: Response,
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    user: User | None = Depends(get_optional_user),
    session_token: str | None = Cookie(default=None, alias="stp_session"),
) -> None:
    await auth_service.revoke_session(
        db,
        settings,
        raw_token=session_token,
        actor_user_id=user.id if user else None,
    )
    _clear_session_cookie(response, settings)


@router.get("/me", response_model=UserPublic)
async def me(user: User = Depends(get_current_user)) -> UserPublic:
    return UserPublic.model_validate(user)
