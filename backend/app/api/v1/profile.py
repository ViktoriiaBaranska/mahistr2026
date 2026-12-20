from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from ...core.config import get_settings
from ...db.models import Profile, User
from ...schemas import Message, ProfileOut, ProfileUpdate, UserOut
from ...services import storage
from ..deps import DB, CurrentUser

router = APIRouter(prefix="/profile", tags=["profile"])


def user_out(user: User) -> UserOut:
    out = UserOut.model_validate(user)
    if user.profile is not None:
        out.profile = ProfileOut.model_validate(user.profile)
        out.profile.has_avatar = bool(user.profile.avatar_path)
    return out


@router.get("", response_model=UserOut)
def get_profile(user: CurrentUser):
    return user_out(user)


@router.put("", response_model=UserOut)
def update_profile(data: ProfileUpdate, user: CurrentUser, db: DB):
    if user.profile is None:
        user.profile = Profile()
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(user if k in ("first_name", "last_name") else user.profile, k, v)
    db.commit()
    db.refresh(user)
    return user_out(user)


@router.post("/avatar", response_model=Message)
async def upload_avatar(user: CurrentUser, db: DB, file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > get_settings().max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Файл завеликий")
    path = storage.root() / "avatars" / f"{user.id}.jpg"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        storage.save_image(data, path, max_side=512, keep_exif=False)
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Непідтримуваний або пошкоджений файл зображення")
    if user.profile is None:
        user.profile = Profile()
    user.profile.avatar_path = storage.rel(path)
    db.commit()
    return Message(message="Аватар оновлено")


@router.get("/avatar")
def get_avatar(user: CurrentUser):
    if not (user.profile and user.profile.avatar_path):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Аватар не задано")
    return FileResponse(storage.abs_path(user.profile.avatar_path), media_type="image/jpeg")
