from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import ALLOW_DEMO_LOGIN_HINTS
from app.database import get_db
from app.models import ProductionUnit, User
from app.schemas import LoginRequest
from app.security import (
    ROLE_LABELS,
    create_access_token,
    get_current_user,
    log_audit,
    verify_secret,
)
from app.services.analytics import get_data_provenance
from app.services.seed import DEMO_USERS

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _serialize_user(user: User, db: Session) -> dict:
    unit_name = None
    if user.unit_id:
        u = db.query(ProductionUnit).filter(ProductionUnit.id == user.unit_id).first()
        unit_name = u.name if u else None
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "role_label": ROLE_LABELS.get(user.role, user.role),
        "unit_id": user.unit_id,
        "unit_name": unit_name,
        "is_active": user.is_active,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


@router.get("/meta")
def auth_meta(db: Session = Depends(get_db)):
    return {
        "app_name": "SmartMushroom-Ethiopia",
        "technical_name": "Smart Circular Bioeconomy and Mushroom Production Monitoring System (SCBM-PMS)",
        "allow_demo_login_hints": ALLOW_DEMO_LOGIN_HINTS,
        "provenance": get_data_provenance(db),
        "demo_accounts": (
            [
                {
                    "username": uname,
                    "password": pwd,
                    "role": role,
                    "role_label": ROLE_LABELS.get(role, role),
                    "full_name": fname,
                    "unit_code": ucode,
                }
                for uname, _em, fname, pwd, role, ucode in DEMO_USERS
            ]
            if ALLOW_DEMO_LOGIN_HINTS
            else []
        ),
    }


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    ident = payload.username.strip().lower()
    user = (
        db.query(User)
        .filter((User.username == ident) | (User.email == ident))
        .first()
    )
    if not user or not verify_secret(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact ECUSTA-HLI system administrator.",
        )
    user.last_login_at = datetime.now(timezone.utc)
    log_audit(db, user, "LOGIN", "user", user.id, user.unit_id)
    db.commit()
    token = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user, db),
    }


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize_user(user, db)

