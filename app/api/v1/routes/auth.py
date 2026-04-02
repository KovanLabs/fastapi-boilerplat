from fastapi import APIRouter, HTTPException, status

from app.api.deps import AuthContextDep, PostgresSessionDep
from app.core.config import get_settings
from app.schemas.auth import (
    AuthenticatedUser,
    AuthProviderInfo,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.services.auth_service import (
    authenticate_user,
    get_user_by_email,
    issue_access_token,
    register_user,
)

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()


def _enforce_custom_jwt_auth_flow() -> None:
    if settings.auth_provider_normalized != "custom_jwt":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "This endpoint is only available when AUTH_PROVIDER=custom_jwt. "
                f"Current provider is {settings.auth_provider_normalized}."
            ),
        )


@router.get("/provider", response_model=AuthProviderInfo)
async def auth_provider_info() -> AuthProviderInfo:
    provider = settings.auth_provider_normalized
    headers: list[str] = ["Authorization: Bearer <token>"]
    if provider == "api_key":
        headers = [f"{settings.static_api_key_header}: <api-key>"]

    return AuthProviderInfo(
        auth_provider=provider,
        login_enabled=provider == "custom_jwt",
        register_enabled=provider == "custom_jwt",
        required_headers=headers,
    )


@router.post("/register", response_model=AuthenticatedUser, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, session: PostgresSessionDep) -> AuthenticatedUser:
    _enforce_custom_jwt_auth_flow()
    existing = await get_user_by_email(session, payload.email)
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")

    user = await register_user(session, payload)
    return AuthenticatedUser.model_validate(user)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, session: PostgresSessionDep) -> TokenResponse:
    _enforce_custom_jwt_auth_flow()
    user = await authenticate_user(session, payload.email, payload.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = issue_access_token(user)
    return TokenResponse(access_token=token)


@router.get("/validate", response_model=AuthenticatedUser)
async def validate_auth_context(auth_context: AuthContextDep) -> AuthenticatedUser:
    return AuthenticatedUser.model_validate(auth_context.user)
