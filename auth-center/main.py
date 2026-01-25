from fastapi import FastAPI, Depends, HTTPException, Header, Cookie
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
import uuid
import time
import os
from typing import Optional
from valkey import Valkey  # pip install valkey
from dao import lifespan, get_users_dao, Pgdao
from utils import hash_password, verify_password
from models import LoginRequest, DbUser, TOTPVerifyRequest
import pyotp


app = FastAPI(lifespan=lifespan)

VALKEY_HOST = os.getenv("VALKEY_HOST", "localhost")
VALKEY_PORT = int(os.getenv("VALKEY_PORT", 6379))
TOKEN_TTL = 3600  # 1 час

valkey = Valkey(host=VALKEY_HOST, port=VALKEY_PORT, decode_responses=True)

@app.post("/auth/login")
async def login(
            data: LoginRequest,
            pgdao: Pgdao = Depends(get_users_dao),
            original_uri: Optional[str] = Header(None, alias="X-Original-URI")):
    user: DbUser = await pgdao.get_user(data.username)
    if not user or not verify_password(user["password"], data.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = str(uuid.uuid4())
    totp_required = (user.totp_secret is not None and user.totp_secret != "")
    # Сохраняем данные пользователя под токеном
    valkey.hset(f"session:{token}", mapping={
        "uid": user.id,
        "username": data.username,
        "name": user.first_name,
        "surname": user.last_name,
        "created_at": str(time.time()),
        "totp_required": str(int(totp_required)),
    })
    valkey.expire(f"session:{token}", TOKEN_TTL)

    # Редирект обратно на исходный URI (если был)
    redirect_to =  if totp_required else original_uri or "/"
    response = RedirectResponse(url=redirect_to, status_code=303)
    response.set_cookie(key="access_token", value=token, httponly=True, max_age=TOKEN_TTL)
    return response


@app.post("/auth/verify-totp")
async def verify_totp(
            request_body: TOTPVerifyRequest,
            access_token: str = Cookie(),
            pgdao: Pgdao = Depends(get_users_dao)):
    
    session_key = f"session:{access_token}"

    # 1. Получить сессию
    session_data = valkey.hgetall(session_key)
    if not session_data:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    # 2. Проверить, требуется ли TOTP вообще
    if session_data.get("totp_required") != "1":
        raise HTTPException(status_code=400, detail="TOTP not required for this session")


    user: DbUser = await pgdao.get_user(session_data["username"])
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")


    # 2. Проверить, включена ли 2FA
    if not user.totp_secret:
        raise HTTPException(status_code=400, detail="TOTP not enabled for this user")

    # 3. Проверить код
    totp = pyotp.TOTP(user.totp_secret)
    if not totp.verify(request_body.code, valid_window=1):  # ±30 секунд
        raise HTTPException(status_code=401, detail="Invalid or expired TOTP code")

    # 4. Создать сессию (аналогично /login)
    valkey.hset(f"session:{access_token}", mapping={ **session_data, "totp_required": "0"})
    valkey.expire(f"session:{access_token}", TOKEN_TTL)

    return {"message": "TOTP verified successfully", "temp_token": access_token}

@app.post("/verify")
async def verify_token(authorization: Optional[str] = Header(None)):
    # Поддержка Bearer токена или Cookie 
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    else:
        # Nginx не передаёт cookie в auth_request, поэтому лучше использовать заголовок
        # В продакшене — передавайте токен в заголовке `Authorization: Bearer ...`
        raise HTTPException(status_code=401, detail="No token")

    session_key = f"session:{token}"
    if not valkey.exists(session_key):
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    # Обновляем TTL при каждом доступе
    valkey.expire(session_key, TOKEN_TTL)

    data = valkey.hgetall(session_key)
    if data["totp_required"] != "0":
        print("Totp authentification requred")
        raise HTTPException(status_code=401, detail="Totp authentification requred")

    # Передаём данные через заголовки обратно в Nginx
    return {
        "X-UID": data["uid"],
        "X-Login": data["login"],
        "X-Name": data["name"],
        "X-Surname": data["surname"]
    }

