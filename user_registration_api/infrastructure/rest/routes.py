"""REST routes for user registration and activation."""

from fastapi import APIRouter, status

from user_registration_api.infrastructure.rest.dependencies import (
    ActivateAccountDep,
    BasicAuthDep,
    RegisterUserDep,
    ResendActivationCodeDep,
)
from user_registration_api.infrastructure.rest.mappers import to_user_response
from user_registration_api.infrastructure.rest.schemas import ActivationRequest, RegisterRequest, UserResponse

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["users"])


@router.post("/users", status_code=status.HTTP_201_CREATED)
async def register_user(body: RegisterRequest, service: RegisterUserDep) -> UserResponse:
    """Register a new user and send them an activation code."""
    user = await service.register(email=body.email, password=body.password)
    return to_user_response(user)


@router.post("/users/activation", status_code=status.HTTP_200_OK)
async def activate_account(
    body: ActivationRequest,
    credentials: BasicAuthDep,
    service: ActivateAccountDep,
) -> UserResponse:
    """Activate an account with a 4-digit code (Basic Auth identifies the user)."""
    user = await service.activate(
        email=credentials.username,
        password=credentials.password,
        code=body.code,
    )
    return to_user_response(user)


@router.post("/users/activation-code", status_code=status.HTTP_202_ACCEPTED)
async def resend_activation_code(credentials: BasicAuthDep, service: ResendActivationCodeDep) -> None:
    """Issue and email a fresh activation code for a pending account (Basic Auth)."""
    await service.resend(email=credentials.username, password=credentials.password)
