from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from sqlalchemy import select

from ...core.config import get_settings
from ...core.security import create_access_token, hash_password, new_verify_token, verify_password
from ...db.models import Profile, User, utcnow
from ...schemas import LoginIn, Message, RegisterIn, TokenOut, UserOut
from ...services.email import send_verification_email
from ..deps import DB, CurrentUser
from .profile import user_out

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=Message, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, db: DB, bg: BackgroundTasks):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Користувач з такою поштою вже існує")
    s = get_settings()
    token = new_verify_token()
    user = User(email=email, password_hash=hash_password(data.password), first_name=data.first_name,
                last_name=data.last_name, is_verified=not s.require_email_verification, verify_token=token,
                verify_token_expires=utcnow() + timedelta(hours=s.verify_token_hours))
    user.profile = Profile(gender=data.gender, height_cm=data.height_cm, weight_kg=data.weight_kg,
                           target_weight_kg=data.target_weight_kg)
    db.add(user)
    db.commit()
    if s.require_email_verification:
        bg.add_task(send_verification_email, email, token)
        return Message(message="Користувача зареєстровано. Підтвердіть пошту.")
    return Message(message="Користувача зареєстровано.")


@router.get("/verify/{token}", response_model=Message)
def verify_email(token: str, db: DB):
    user = db.scalar(select(User).where(User.verify_token == token))
    if user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Недійсне посилання підтвердження")
    if user.is_verified:   # link opened twice (mail scanners, React StrictMode, double click) -> not an error
        return Message(message="Пошту вже підтверджено")
    if user.verify_token_expires and user.verify_token_expires < utcnow():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Термін дії посилання минув. Надішліть лист повторно.")
    # the token is kept (only marks the user verified) so a repeated click shows "already verified"
    user.is_verified = True
    db.commit()
    return Message(message="Пошту підтверджено")


@router.post("/resend-verification", response_model=Message)
def resend(data: LoginIn, db: DB, bg: BackgroundTasks):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if user and not user.is_verified and verify_password(data.password, user.password_hash):  # new token
        user.verify_token = new_verify_token()
        user.verify_token_expires = utcnow() + timedelta(hours=get_settings().verify_token_hours)
        db.commit()
        bg.add_task(send_verification_email, user.email, user.verify_token)
    return Message(message="Якщо обліковий запис існує і не підтверджений, лист надіслано")


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: DB):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Невірна електронна пошта або пароль")
    if not user.is_verified:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Підтвердіть електронну пошту перед входом")
    return TokenOut(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user_out(user)
