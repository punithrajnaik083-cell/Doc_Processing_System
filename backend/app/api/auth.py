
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
)
from firebase_admin import auth as firebase_auth
from firebase_admin.exceptions import FirebaseError

from app.firebase_admin import initialize_firebase
from app.schemas import FirebaseLogin


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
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

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip() if payload.full_name else None,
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

    access_token = create_access_token(str(user.id))

    return {
        "access_token": access_token,
        "user": user,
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

        if not user.full_name and full_name:
            user.full_name = full_name

    else:
        user = User(
            email=email,
            firebase_uid=firebase_uid,
            full_name=full_name,
            password_hash=None,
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



