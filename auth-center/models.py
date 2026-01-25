from pydantic import BaseModel
from dataclasses import dataclass

class LoginRequest(BaseModel):
    username: str
    password: str 

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class TOTPVerifyRequest(BaseModel):
    code: str  # 6-значный TOTP-код от Google Authenticator и т.п.


@dataclass
class DbUser:
    id: int
    username: str
    email: str
    password_hash: str
    totp_secret: str
    first_name: str
    last_name: str
    is_active: bool