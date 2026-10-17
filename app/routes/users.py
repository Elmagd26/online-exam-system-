from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models.models import User
from app.schemas.schemas import UserOut, UserPromote
from app.services.auth_service import require_admin
from app.cache import cache_get, cache_set, cache_delete, key_users_list, TTL_USERS_LIST
from app.logger import logger

router = APIRouter(prefix="/users", tags=["Users (Admin)"])


@router.get("/", response_model=List[UserOut])
def get_all_users(db: Session = Depends(get_db), admin=Depends(require_admin)):
    cached = cache_get(key_users_list())
    if cached is not None:
        return cached
    users = db.query(User).all()
    result = [UserOut.model_validate(u).model_dump() for u in users]
    cache_set(key_users_list(), result, TTL_USERS_LIST)
    return users


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.put("/{user_id}/role", response_model=UserOut)
def change_user_role(user_id: int, body: UserPromote, db: Session = Depends(get_db), admin=Depends(require_admin)):
    if body.role not in ("admin", "student"):
        raise HTTPException(status_code=422, detail="Role must be 'admin' or 'student'")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.username == admin.username:
        raise HTTPException(status_code=400, detail="Cannot change your own role")
    old_role = user.role
    user.role = body.role
    db.commit()
    db.refresh(user)
    cache_delete(key_users_list())
    logger.info(f"CRUD | User id={user_id} role changed: {old_role} → {body.role} by admin={admin.username}")
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(user)
    db.commit()
    cache_delete(key_users_list())
    logger.info(f"CRUD | User id={user_id} username='{user.username}' deleted by admin={admin.username}")
