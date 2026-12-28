from fastapi import APIRouter, Depends, HTTPException
from db import execute_read, execute_write
import bcrypt
from pydantic import BaseModel
from auth import verify_token
from cajas.roles import ROLES

router = APIRouter(prefix="/api/usuarios", tags=["usuarios"])

ROLES_PERMITIDOS = set(ROLES)

class UserCreate(BaseModel):
    username: str
    password: str
    role: str
    nombre_completo: str = ""

class PasswordChange(BaseModel):
    new_password: str

class PerfilUpdate(BaseModel):
    foto_url: str = ""
    puesto: str = ""

class NombreUpdate(BaseModel):
    nombre_completo: str = ""

@router.get("/me")
def mi_perfil(current_user=Depends(verify_token)):
    """Devuelve foto_url, puesto y nombre_completo del usuario en sesion — accesible para cualquier rol."""
    rows = execute_read(
        "SELECT id, username, role, foto_url, puesto, nombre_completo FROM users WHERE username = %s",
        (current_user["username"],)
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return rows[0]

@router.get("/tecnicos")
def listar_tecnicos(current_user=Depends(verify_token)):
    """Lista liviana (username + nombre) de todos los técnicos — accesible para
    cualquier rol autenticado. La usan los propios técnicos para elegir con
    quién trabajaron una evidencia en equipo (no expone datos administrativos,
    a diferencia de listar_usuarios abajo)."""
    return execute_read(
        "SELECT username, nombre_completo FROM users WHERE role='tecnico' ORDER BY username"
    )

@router.get("/")
def listar_usuarios(current_user=Depends(verify_token)):
    """Ver la lista es distinto a administrar usuarios: el líder la necesita
    para poder elegir a qué técnico asignarle una tarea, pero sigue sin
    poder crear/editar/eliminar usuarios (ver endpoints abajo, admin-only)."""
    if current_user["role"] == "tecnico":
        raise HTTPException(status_code=403, detail="Acceso denegado")
    return execute_read(
        "SELECT id, username, role, foto_url, puesto, nombre_completo FROM users ORDER BY role, username"
    )

@router.put("/{user_id}/perfil")
def actualizar_perfil(user_id: int, data: PerfilUpdate, current_user=Depends(verify_token)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Solo administradores")
    execute_write(
        "UPDATE users SET foto_url = %s, puesto = %s WHERE id = %s",
        (data.foto_url or None, data.puesto or None, user_id)
    )
    return {"mensaje": "Perfil actualizado correctamente"}

@router.put("/{user_id}/nombre")
def actualizar_nombre(user_id: int, data: NombreUpdate, current_user=Depends(verify_token)):
    """Permite al administrador definir el nombre real que se mostrará en gráficas y horarios."""
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Solo administradores")
    execute_write(
        "UPDATE users SET nombre_completo = %s WHERE id = %s",
        (data.nombre_completo.strip() or None, user_id)
    )
    return {"mensaje": "Nombre actualizado correctamente"}

@router.post("/")
def crear_usuario(user: UserCreate, current_user=Depends(verify_token)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Solo administradores")
    if user.role not in ROLES_PERMITIDOS:
        raise HTTPException(status_code=400, detail=f"Rol inválido. Usa: {ROLES_PERMITIDOS}")
    if len(user.password) < 8:
        raise HTTPException(status_code=400, detail="La contraseña debe tener al menos 8 caracteres")
    existing = execute_read("SELECT id FROM users WHERE username = %s", (user.username,))
    if existing:
        raise HTTPException(status_code=400, detail="El nombre de usuario ya existe")
    from licencia import limite_usuarios
    maximo = limite_usuarios()
    if maximo:
        total = execute_read("SELECT COUNT(*) AS n FROM users")[0]["n"]
        if total >= maximo:
            raise HTTPException(
                status_code=403,
                detail=f"Tu licencia permite hasta {maximo} usuarios y ya los alcanzaste. Contacta a tu proveedor para ampliar el plan.")
    hashed_password = bcrypt.hashpw(user.password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    execute_write(
        "INSERT INTO users (username, password, role, nombre_completo) VALUES (%s,%s,%s,%s)",
        (user.username, hashed_password, user.role, user.nombre_completo.strip() or None)
    )
    return {"mensaje": "Usuario creado", "username": user.username, "role": user.role}

@router.put("/{user_id}/password")
def cambiar_password(user_id: int, data: PasswordChange, current_user=Depends(verify_token)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Solo administradores")
    if not data.new_password or len(data.new_password) < 8:
        raise HTTPException(status_code=400, detail="La contraseña debe tener al menos 8 caracteres")
    hashed = bcrypt.hashpw(data.new_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    execute_write("UPDATE users SET password = %s WHERE id = %s", (hashed, user_id))
    return {"mensaje": "Contraseña actualizada correctamente"}

@router.delete("/{user_id}")
def eliminar_usuario(user_id: int, current_user=Depends(verify_token)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Solo administradores")
    propio = execute_read("SELECT id FROM users WHERE username=%s", (current_user["username"],))
    if propio and propio[0]["id"] == user_id:
        raise HTTPException(status_code=409, detail="No puedes eliminar tu propio usuario")
    execute_write("DELETE FROM users WHERE id=%s", (user_id,))
    return {"mensaje": "Usuario eliminado"}
