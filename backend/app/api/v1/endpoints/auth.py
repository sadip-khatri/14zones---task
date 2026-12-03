from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, DbSession
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import UserCreate, UserOut
from app.usecases import auth as auth_usecase

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new customer account",
)
def register(data: UserCreate, db: DbSession):
    return auth_usecase.register_customer(db, data)


@router.post("/login", response_model=TokenResponse, summary="Log in with email and password (JSON)")
def login(data: LoginRequest, db: DbSession):
    return auth_usecase.authenticate(db, data.email, data.password)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="OAuth2 form login (used by the Swagger 'Authorize' button)",
    description="Same as `/auth/login` but form-encoded. Put your **email** in the `username` field.",
)
def login_form(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    return auth_usecase.authenticate(db, form.username, form.password)


@router.get("/me", response_model=UserOut, summary="Get the current user's profile")
def me(user: CurrentUser):
    return user
