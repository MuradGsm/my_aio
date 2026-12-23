import base64
import hashlib
import hmac
import json
import secrets
import time
from redis import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import cache
from app.core.config import settings
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut


class AuthError(Exception):
    pass


class EmailAlreadyExists(AuthError):
    pass


class InvalidCredentials(AuthError):
    pass


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(part: str) -> bytes:
    pad = "=" * (-len(part) % 4)
    return base64.urlsafe_b64decode((part + pad).encode("ascii"))


PBKDF2_ITERATIONS = 600_000
OLD_ITERATIONS = 120_000  # хеши старого вида "salt$hash"


def _pbkdf2(password: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{PBKDF2_ITERATIONS}${salt.hex()}${_pbkdf2(password, salt, PBKDF2_ITERATIONS).hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        parts = stored.split("$")
        iterations = int(parts[0]) if len(parts) == 3 else OLD_ITERATIONS
        salt_hex, dk_hex = parts[-2:]
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
    except ValueError:
        return False
    return hmac.compare_digest(_pbkdf2(password, salt, iterations), expected)


TOKEN_TTL = 60 * 60 * 24 * 7
RESET_TTL = 60 * 30


def _reset_key(token: str) -> str:
    return "auth:reset:" + hashlib.sha256(token.encode()).hexdigest()


def _is_revoked(user_id: int, issued_at: int) -> bool:
    try:
        valid_after = cache.client.get(f"auth:valid_after:{user_id}")
    except RedisError:
        return False
    return valid_after is not None and issued_at < int(valid_after)


def create_access_token(user_id: int, expires_in: int = TOKEN_TTL) -> str:
    secret = settings.secret_key.encode("utf-8")
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64url_encode(
        json.dumps({"sub": str(user_id), "exp": int(time.time()) + expires_in}, separators=(",", ":")).encode()
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url_encode(hmac.new(secret, signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def decode_access_token(token: str) -> int:
    secret = settings.secret_key.encode("utf-8")
    parts = token.split(".")
    if len(parts) != 3:
        raise InvalidCredentials("Некорректный токен")
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = _b64url_encode(hmac.new(secret, signing_input, hashlib.sha256).digest())
    if not hmac.compare_digest(sig_b64, expected_sig):
        raise InvalidCredentials("Неверная подпись токена")
    try:
        payload = json.loads(_b64url_decode(payload_b64))
        exp = int(payload.get("exp", 0))
        sub = int(payload.get("sub", 0))
    except Exception as e:
        raise InvalidCredentials("Повреждённый payload токена") from e
    if exp < int(time.time()) or sub <= 0:
        raise InvalidCredentials("Токен истёк")
    if _is_revoked(sub, exp - TOKEN_TTL):
        raise InvalidCredentials("Пароль был изменён, войдите заново")
    return sub


class AuthService:
    def __init__(self, db: Session):
        self.db = db

    def register(self, data: RegisterRequest) -> TokenResponse:
        email = data.email.strip().lower()
        exists = self.db.scalar(select(User.id).where(User.email == email))
        if exists is not None:
            raise EmailAlreadyExists("Пользователь с таким email уже существует")

        user = User(
            email=email,
            password_hash=hash_password(data.password),
            name=data.name.strip(),
            phone=data.phone.strip(),
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return TokenResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user))

    def login(self, data: LoginRequest) -> TokenResponse:
        email = data.email.strip().lower()
        user = self.db.scalar(select(User).where(User.email == email))
        if user is None or not verify_password(data.password, user.password_hash):
            raise InvalidCredentials("Неверный email или пароль")
        if user.is_banned:
            raise InvalidCredentials("Аккаунт заблокирован")
        return TokenResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user))
    def create_reset_token(self, email: str) -> str | None:
        user_id = self.db.scalar(select(User.id).where(User.email == email.strip().lower()))
        if user_id is None:
            return None
        token = secrets.token_urlsafe(32)
        cache.client.setex(_reset_key(token), RESET_TTL, user_id)
        return token

    def reset_password(self, token: str, password: str) -> None:
        user_id = cache.client.getdel(_reset_key(token))  # одноразовый
        user = self.db.get(User, int(user_id)) if user_id else None
        if user is None:
            raise InvalidCredentials("Ссылка недействительна или устарела. Запросите новую.")
        user.password_hash = hash_password(password)
        self.db.commit()
        # все токены, выданные до смены пароля, перестают работать
        cache.client.setex(f"auth:valid_after:{user.id}", TOKEN_TTL, int(time.time()))
