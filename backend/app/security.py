import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

import jwt
from fastapi import Depends, HTTPException, Header, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import ACCESS_TOKEN_EXPIRE_MINUTES, JWT_ALGORITHM, JWT_SECRET
from app.database import get_db
from app.models import AuditLog, Sensor, User

bearer_scheme = HTTPBearer(auto_error=False)

ALL_ROLES = [
    "admin",
    "project_manager",
    "technical_officer",
    "iot_officer",
    "community_leader",
    "data_entry",
    "viewer",
]

ROLE_LABELS = {
    "admin": "System Administrator",
    "project_manager": "Project Manager",
    "technical_officer": "Technical Officer",
    "iot_officer": "IoT Monitoring Officer",
    "community_leader": "Community Production Leader",
    "data_entry": "Data-Entry Officer",
    "viewer": "Viewer / Evaluator",
}

UNIT_SCOPED_ROLES = {"community_leader", "data_entry"}


def hash_secret(plain: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt, 120_000)
    return f"pbkdf2_sha256${salt.hex()}${dk.hex()}"


def verify_secret(plain: str, stored: str) -> bool:
    try:
        scheme, salt_hex, dk_hex = stored.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        actual = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def generate_device_api_key() -> tuple[str, str, str]:
    raw_key = f"sme_{secrets.token_urlsafe(24)}"
    prefix = raw_key[:10]
    key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    return raw_key, prefix, key_hash


def verify_device_key(raw_key: str, stored_hash: str) -> bool:
    actual = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    return hmac.compare_digest(actual, stored_hash)


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "unit_id": user.unit_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = int(payload.get("sub"))
    except (jwt.PyJWTError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
        )
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account not found.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This user account has been deactivated.")
    return user


def require_roles(allowed_roles: Iterable[str]):
    allowed = set(allowed_roles)

    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied for role '{ROLE_LABELS.get(user.role, user.role)}'.",
            )
        return user

    return _checker


def enforce_unit_scope(user: User, requested_unit_id: Optional[int]) -> Optional[int]:
    """Ensure unit-scoped roles can only read/write their assigned unit."""
    if user.role in UNIT_SCOPED_ROLES:
        if user.unit_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account is not assigned to a production unit. Contact the administrator.",
            )
        if requested_unit_id is not None and requested_unit_id != user.unit_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access restricted to your assigned production unit.",
            )
        return user.unit_id
    return requested_unit_id


def assert_record_unit_access(user: User, record_unit_id: Optional[int]) -> None:
    if user.role in UNIT_SCOPED_ROLES:
        if user.unit_id is None or record_unit_id != user.unit_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access restricted to records belonging to your assigned production unit.",
            )


def authenticate_device(
    x_device_key: Optional[str] = Header(default=None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
) -> Sensor:
    if not x_device_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Device-Key header.",
        )
    prefix = x_device_key[:10]
    candidates = db.query(Sensor).filter(Sensor.api_key_prefix == prefix).all()
    matched = None
    for s in candidates:
        if verify_device_key(x_device_key, s.api_key_hash):
            matched = s
            break
    if not matched:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid device API key.")
    if not matched.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sensor device has been deactivated.")
    return matched


def log_audit(
    db: Session,
    user: Optional[User],
    action: str,
    entity_type: str,
    entity_id: Optional[str | int] = None,
    unit_id: Optional[int] = None,
    details: Optional[dict] = None,
) -> None:
    entry = AuditLog(
        user_id=user.id if user else None,
        username=user.username if user else "system/iot",
        role=user.role if user else "device",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        unit_id=unit_id,
        details_json=details or {},
    )
    db.add(entry)

