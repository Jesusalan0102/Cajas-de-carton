import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from auth import create_access_token, verify_password, verify_token

_fallos = defaultdict(deque)          # (ip, usuario) -> momentos de intentos fallidos
MAX_FALLOS, VENTANA_SEG = 8, 600


# ── Router principal de autenticación ────────────────────────────────────────
router = APIRouter()

class LoginRequest(BaseModel):
    username: str
    password: str

@router.post("/login")
def login(data: LoginRequest, request: Request):
    """
    Autentica con username + password y devuelve un JWT.
    Compatible con hashes generados por passlib[bcrypt] ya existentes en la BD.
    """
    from db import execute_read
    clave = (request.client.host if request.client else "?", data.username.lower())
    fallos = _fallos[clave]
    while fallos and time.time() - fallos[0] > VENTANA_SEG:
        fallos.popleft()
    if len(fallos) >= MAX_FALLOS:
        raise HTTPException(status_code=429, detail="Demasiados intentos. Espera unos minutos.")
    rows = execute_read(
        "SELECT id, username, password, role FROM users WHERE username = %s",
        (data.username,)
    )
    if not rows:
        fallos.append(time.time())
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos",
        )
    user = rows[0]
    if not verify_password(data.password, user["password"]):
        fallos.append(time.time())
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos",
        )
    fallos.clear()
    token = create_access_token(
        data={"sub": user["username"], "role": user["role"]}
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": user["username"],
        "role": user["role"],
    }


# ── Refresh router ────────────────────────────────────────────────────────────
refresh_router = APIRouter()

@refresh_router.post("/refresh")
def refresh_token(current_user: dict = Depends(verify_token)):
    """Renueva el JWT sin requerir contraseña."""
    new_token = create_access_token(
        data={"sub": current_user["username"], "role": current_user["role"]}
    )
    return {
        "access_token": new_token,
        "token_type": "bearer",
        "username": current_user["username"],
        "role": current_user["role"],
    }
