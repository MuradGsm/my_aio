from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status
from redis import RedisError

from app.api.deps import CurrentUserDep, DbDep
from app.core.config import settings
from app.core.ratelimit import clear, client_ip, limit_auth
from app.schemas.auth import (
    ForgotRequest, LoginRequest, RegisterRequest, ResetRequest, TokenResponse, UserOut,
)
from app.services.mail_service import send_reset_link
from app.services.auth_service import AuthService, EmailAlreadyExists, InvalidCredentials

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, request: Request, db: DbDep):
    ip = client_ip(request)
    limit_auth(
        (f"register:hour:{ip}", settings.register_per_hour, 3600),
        (f"register:day:{ip}", settings.register_per_day, 86400),
    )
    try:
        return AuthService(db).register(data)
    except EmailAlreadyExists as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, request: Request, db: DbDep):
    ip = client_ip(request)
    key = f"login:{ip}:{data.email.lower()}"
    limit_auth((f"login:{ip}", 30, 900), (key, 5, 900))
    try:
        result = AuthService(db).login(data)
    except InvalidCredentials as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e)) from e
    clear(key)
    return result


@router.post("/forgot")
def forgot(data: ForgotRequest, request: Request, db: DbDep, tasks: BackgroundTasks):
    limit_auth((f"forgot:{client_ip(request)}", 10, 3600), (f"forgot:{data.email.lower()}", 3, 3600))
    try:
        token = AuthService(db).create_reset_token(data.email)
    except RedisError as e:
        raise HTTPException(503, "Сервис временно недоступен.") from e
    if token:
        tasks.add_task(send_reset_link, data.email, f"{settings.public_url.rstrip('/')}/#/reset/{token}")
    # ответ одинаковый, есть такой email или нет
    return {"message": "Если такой email зарегистрирован, мы отправили ссылку."}


@router.post("/reset")
def reset(data: ResetRequest, request: Request, db: DbDep):
    limit_auth((f"reset:{client_ip(request)}", 10, 900))
    try:
        AuthService(db).reset_password(data.token, data.password)
    except InvalidCredentials as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from e
    except RedisError as e:
        raise HTTPException(503, "Сервис временно недоступен.") from e
    return {"message": "Пароль изменён. Войдите с новым паролем."}


@router.get("/me", response_model=UserOut)
def me(current_user: CurrentUserDep):
    return UserOut.model_validate(current_user)