from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import User
from app.schemas.schemas import UserCreate, UserLogin, UserOut, Token
from app.config import hash_password, verify_password, create_access_token
from app.services.auth_service import get_current_user
from app.logger import logger
from app.monitoring import AUTH_EVENTS

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == user_data.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")
    if db.query(User).filter(User.email == user_data.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        username=user_data.username,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
        role="student",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    AUTH_EVENTS.labels(event_type="register").inc()
    logger.info(f"AUTH | New student registered: username='{user.username}'")
    return user


@router.post("/login", response_model=Token)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == credentials.username).first()
    if not user or not verify_password(credentials.password, user.hashed_password):
        AUTH_EVENTS.labels(event_type="login_failure").inc()
        logger.warning(f"AUTH | Login FAILED for username='{credentials.username}'")
        raise HTTPException(status_code=401, detail="Invalid username or password")
    if not user.is_active:
        logger.warning(f"AUTH | Login attempt on deactivated account: username='{credentials.username}'")
        raise HTTPException(status_code=403, detail="Account is deactivated")

    token = create_access_token({"sub": user.username, "role": user.role})
    AUTH_EVENTS.labels(event_type="login_success").inc()
    logger.info(f"AUTH | Login SUCCESS: username='{user.username}' role='{user.role}'")
    return {"access_token": token, "token_type": "bearer", "role": user.role, "username": user.username}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
