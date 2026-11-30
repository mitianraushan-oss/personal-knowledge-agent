from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.api.deps import AuthenticatedUser, DBSession
from app.models import Role, User
from app.schemas import RegisterRequest, TokenResponse, UserResponse
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
PASSWORD_FORM = Depends()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: DBSession) -> UserResponse:
    if await db.scalar(select(User).where(func.lower(User.email) == payload.email.lower())):
        raise HTTPException(status_code=409, detail="Email is already registered")
    role = await db.scalar(select(Role).where(Role.name == "user"))
    if role is None:
        role = Role(name="user")
        db.add(role)
        await db.flush()
    user = User(
        email=payload.email.lower(),
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
        role=role,
    )
    db.add(user)
    try:
        await db.commit()
    except Exception as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered") from exc
    await db.refresh(user, ["role"])
    return UserResponse(
        id=user.id, email=user.email, display_name=user.display_name, role=role.name
    )


@router.post("/token", response_model=TokenResponse)
async def token(db: DBSession, form: OAuth2PasswordRequestForm = PASSWORD_FORM) -> TokenResponse:
    email = form.username.lower()
    user = await db.scalar(
        select(User).options(selectinload(User.role)).where(func.lower(User.email) == email)
    )
    if user is None or not user.is_active or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    return TokenResponse(access_token=create_access_token(user.id, user.email))


@router.get("/me", response_model=UserResponse)
async def me(user: AuthenticatedUser) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=user.role.name if user.role else "user",
    )
