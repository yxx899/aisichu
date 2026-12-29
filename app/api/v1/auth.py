from fastapi import APIRouter, Depends, HTTPException, status

from app import db
from app.models.schemas import LoginRequest, RegisterRequest
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest):
    username = body.username.strip()
    if not (3 <= len(username) <= 20):
        raise HTTPException(status_code=400, detail="用户名长度需在 3 到 20 位之间")
    if not (6 <= len(body.password) <= 32):
        raise HTTPException(status_code=400, detail="密码长度需在 6 到 32 位之间")
    try:
        user = db.create_user(username, hash_password(body.password))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return user


@router.post("/login")
def login(body: LoginRequest):
    user = db.get_user_by_username(body.username.strip())
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = create_access_token(int(user["id"]))
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user["id"], "username": user["username"]},
    }


@router.get("/me")
def me(user=Depends(get_current_user)):
    return {"id": user["id"], "username": user["username"]}
