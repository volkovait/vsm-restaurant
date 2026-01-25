from fastapi import FastAPI, Depends, HTTPException, Header, Cookie,Request,Form
from fastapi.responses import RedirectResponse, HTMLResponse, Response
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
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
async def handle_login(
    request: Request,
    username: str = Form(),
    password: str = Form(),
    next_url: str = Form(default="/"),
    pgdao: Pgdao = Depends(get_users_dao)
):
    # Проверяем учётные данные (так же как в API-ручке)
    user = await pgdao.get_user(username)
    if not user or not verify_password(password, user.password_hash):
        return RedirectResponse(
            url=f"/auth/login?next={next_url}&error=Неверный логин или пароль",
            status_code=303
        )

    token = str(uuid.uuid4())
    totp_required = bool(user.totp_secret and user.totp_secret.strip())
    
    # Сохраняем сессию
    valkey.hset(f"session:{token}", mapping={
        "uid": str(user.id),
        "username": username,
        "name": user.first_name or "",
        "surname": user.last_name or "",
        "created_at": str(time.time()),
        "totp_required": "1" if totp_required else "0"
    })
    valkey.expire(f"session:{token}", TOKEN_TTL)

    # Редирект в зависимости от необходимости TOTP
    if totp_required:
        redirect_to = f"/auth/totp?next={next_url}"
    else:
        redirect_to = next_url

    response = RedirectResponse(url=redirect_to, status_code=303)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        max_age=TOKEN_TTL,
        secure=True,  # Только HTTPS в продакшене
        samesite="lax"
    )
    return response


@app.post("/auth/totp")
async def handle_totp(
    request: Request,
    totp_code: str = Form(),
    next_url: str = Form(default="/"),
    access_token: str = Cookie(None),
    pgdao: Pgdao = Depends(get_users_dao)
):
    if not access_token:
        return RedirectResponse(
            url=f"/auth/login?next={next_url}&error=Сессия истекла",
            status_code=303
        )

    session_key = f"session:{access_token}"
    session_data = valkey.hgetall(session_key)
    
    if not session_data or session_data.get("totp_required") != "1":
        return RedirectResponse(
            url=f"/auth/login?next={next_url}&error=Требуется повторная аутентификация",
            status_code=303
        )

    user = await pgdao.get_user(session_data["username"])
    if not user or not user.totp_secret:
        return RedirectResponse(
            url=f"/auth/login?next={next_url}&error=TOTP отключён для аккаунта",
            status_code=303
        )

    totp = pyotp.TOTP(user.totp_secret)
    if not totp.verify(totp_code, valid_window=1):
        return RedirectResponse(
            url=f"/auth/totp?next={next_url}&error=Неверный TOTP код",
            status_code=303
        )

    # Обновляем сессию: пользователь полностью аутентифицирован
    session_data["totp_required"] = "0"
    valkey.hset(session_key, mapping=session_data)
    valkey.expire(session_key, TOKEN_TTL)

    # Финальный редирект на исходный URL
    response = RedirectResponse(url=next_url, status_code=303)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        max_age=TOKEN_TTL,
        secure=True,
        samesite="lax"
    )
    return response

@app.get("/verify")
async def verify_token(access_token: str = Cookie(None)):
    # для Bearer : authorization: Optional[str] = Header(None)
    # Поддержка Bearer токена или Cookie 
    token = access_token
    # if authorization and authorization.startswith("Bearer "):
    #     # TODO переписать на Bearer а не просто куку
    #     token = authorization[7:]
    if not token:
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
    return Response(status_code = 200,
                    headers = {
                        "X-UID": data["uid"],
                        "X-Login": data["username"],
                        "X-Name":  data.get("name", ""),
                        "X-Surname":  data.get("surname", "")
                    }
    )






# ======= FRONT =========

# Шаблоны (можно создать папку templates/)
templates = Jinja2Templates(directory="templates")



BASE_CSS = """
body { font-family: Arial, sans-serif; max-width: 500px; margin: 2rem auto; padding: 0 1rem; }
.form-container { background: #f8f9fa; padding: 2rem; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
.form-group { margin-bottom: 1rem; }
label { display: block; margin-bottom: 0.5rem; font-weight: bold; }
input[type="text"], input[type="password"] { width: 100%; padding: 0.5rem; border: 1px solid #ccc; border-radius: 4px; }
button { background: #0d6efd; color: white; border: none; padding: 0.75rem 1.5rem; border-radius: 4px; cursor: pointer; font-size: 1rem; }
button:hover { background: #0b5ed7; }
.error { color: #dc3545; margin: 1rem 0; padding: 0.5rem; background: #f8d7da; border-radius: 4px; }
.success { color: #198754; background: #d1e7dd; padding: 0.5rem; border-radius: 4px; margin: 1rem 0; }
.hidden { display: none; }
"""


@app.get("/auth/login", response_class=HTMLResponse)
async def login_page(request: Request):
    # Получаем исходный URL для редиректа после аутентификации
    next_url = request.query_params.get("next", "/")
    
    return templates.TemplateResponse("login.html", {
        "request": request,
        "next_url": next_url,
        "error": request.query_params.get("error")
    }, headers={"Content-Security-Policy": "default-src 'self'"})

@app.get("/auth/totp", response_class=HTMLResponse)
async def totp_page(request: Request):
    next_url = request.query_params.get("next", "/")
    return templates.TemplateResponse("totp.html", {
        "request": request,
        "next_url": next_url,
        "error": request.query_params.get("error")
    }, headers={"Content-Security-Policy": "default-src 'self'"})

