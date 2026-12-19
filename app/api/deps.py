from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.user import User
from app.services.auth_service import InvalidCredentials, decode_access_token
from app.services.listing_service import ListingService

DbDep = Annotated[Session, Depends(get_db)]


def get_listing_service(db: DbDep) -> ListingService:
    return ListingService(db)


ListingServiceDep = Annotated[ListingService, Depends(get_listing_service)]


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


def get_optional_user(
    db: DbDep,
    authorization: Annotated[str | None, Header()] = None,
) -> User | None:
    token = _extract_bearer(authorization)
    if not token:
        return None
    try:
        user_id = decode_access_token(token)
    except InvalidCredentials:
        return None
    user = db.get(User, user_id)
    return None if user is None or user.is_banned else user


def get_current_user(
    db: DbDep,
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Требуется токен")
    try:
        user_id = decode_access_token(token)
    except InvalidCredentials as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e)) from e
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Пользователь не найден")
    if user.is_banned:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Аккаунт заблокирован")
    return user


def get_admin_user(user: Annotated[User, Depends(get_current_user)]) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Только для администраторов")
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
OptionalUserDep = Annotated[User | None, Depends(get_optional_user)]