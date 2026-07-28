from fastapi import APIRouter, status

from app.schemas.auth import AuthResponse, AuthUser, LoginRequest, RegisterRequest
from app.services.auth import authenticate_user, register_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest) -> AuthResponse:
    result = register_user(request.email, request.password)
    return AuthResponse(
        access_token=result.access_token,
        token_type="bearer",
        user=AuthUser(id=result.user.id, email=result.user.email),
    )


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest) -> AuthResponse:
    result = authenticate_user(request.email, request.password)
    return AuthResponse(
        access_token=result.access_token,
        token_type="bearer",
        user=AuthUser(id=result.user.id, email=result.user.email),
    )
