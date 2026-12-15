import base64
import hashlib
import hmac
import json
import time
from sqlalchemy import select
from sqlalchemy.orm import Session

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


def hash_password(password: str) -> str:
    salt = hashlib.sha256(f"{time.time_ns()}:{password}".encode()).digest()[:16]
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, dk_hex = stored.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return hmac.compare_digest(actual, expected)


def create_access_token(user_id: int, expires_in: int = 60 * 60 * 24 * 7) -> str:
    secret = getattr(settings, "secret_key", "dev-secret-change-me").encode("utf-8")
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64url_encode(
        json.dumps({"sub": str(user_id), "exp": int(time.time()) + expires_in}, separators=(",", ":")).encode()
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url_encode(hmac.new(secret, signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def decode_access_token(token: str) -> int:
    secret = getattr(settings, "secret_key", "dev-secret-change-me").encode("utf-8")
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
        return TokenResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user))