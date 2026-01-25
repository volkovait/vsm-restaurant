from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request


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