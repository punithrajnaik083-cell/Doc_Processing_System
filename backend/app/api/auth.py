
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db import get_db
from app.models import User
from app.schemas import (
    UserCreate,
    UserLogin,
    UserPublic,
    TokenResponse,
    RegistrationResponse,
    EmailVerificationRequest
)
from firebase_admin import auth as firebase_auth
from firebase_admin.exceptions import FirebaseError

from app.firebase_admin import initialize_firebase
from app.schemas import FirebaseLogin
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from app.email_service import send_verification_email


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: UserCreate,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()

    if "@" not in email or email.startswith("@") or email.endswith("@"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please provide a valid email address",
        )

    existing_user = db.scalar(select(User).where(User.email == email))

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    verification_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(
        verification_token.encode("utf-8")
    ).hexdigest()

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip() if payload.full_name else None,
        is_verified=False,
        verification_token_hash=token_hash,
        verification_token_expires_at=(
            datetime.now(timezone.utc) + timedelta(minutes=30)
        ),
    )

    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    try:
        send_verification_email(email, verification_token)
    except Exception:
        db.delete(user)
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to send the verification email. Please try again later.",
        )

    return RegistrationResponse(
        message="Registration successful. Please check your inbox to verify your email.",
        email=email,
    )

@router.post("/verify-email")
def verify_email(
    payload: EmailVerificationRequest,
    db: Session = Depends(get_db),
):
    token_hash = hashlib.sha256(
        payload.token.encode("utf-8")
    ).hexdigest()

    user = db.scalar(
        select(User).where(
            User.verification_token_hash == token_hash
        )
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification link.",
        )

    expires_at = user.verification_token_expires_at

    if expires_at is None or expires_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification link has expired. Please request a new one.",
        )

    user.is_verified = True
    user.verification_token_hash = None
    user.verification_token_expires_at = None

    db.commit()

    return {
        "message": "Email verified successfully. You can now log in."
    }


@router.post("/login", response_model=TokenResponse)
def login(
    payload: UserLogin,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if user is None or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email before logging in.",
    )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive",
        )

    access_token = create_access_token(str(user.id))

    return {
        "access_token": access_token,
        "user": user,
    }


@router.get("/me", response_model=UserPublic)
def get_profile(
    current_user: User = Depends(get_current_user),
):
    return current_user


@router.post("/google", response_model=TokenResponse)
def google_login(
    payload: FirebaseLogin,
    db: Session = Depends(get_db),
):
    try:
        initialize_firebase()

        decoded_token = firebase_auth.verify_id_token(payload.id_token)

    except (ValueError, FirebaseError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Google sign-in token",
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Google authentication is temporarily unavailable",
        )

    firebase_uid = decoded_token.get("uid")
    email = decoded_token.get("email")
    email_verified = decoded_token.get("email_verified", False)
    full_name = decoded_token.get("name")

    if not firebase_uid or not email or not email_verified:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A verified Google email address is required",
        )

    email = email.strip().lower()

    user = db.scalar(
        select(User).where(User.firebase_uid == firebase_uid)
    )

    if user is None:
        user = db.scalar(
            select(User).where(User.email == email)
        )

    if user is not None:
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account is inactive",
            )

        if user.firebase_uid and user.firebase_uid != firebase_uid:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This email is linked to another Google account",
            )

        user.firebase_uid = firebase_uid
        user.is_verified = True
        user.verification_token_hash = None
        user.verification_token_expires_at = None

        if not user.full_name and full_name:
            user.full_name = full_name

    else:
        user = User(
            email=email,
            firebase_uid=firebase_uid,
            full_name=full_name,
            password_hash=None,
            is_verified=True
        )
        db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to link this Google account. Please try again.",
        )

    access_token = create_access_token(str(user.id))

    return {
        "access_token": access_token,
        "user": user,
    }



