"""Roles y permisos. El rol `tecnico` se conserva en la base y se muestra como «Operador»."""
from fastapi import Depends, HTTPException

from auth import verify_token

ROLES = {
    "admin": "Administrador",
    "visor": "Dirección (solo lectura)",
    "ventas": "Ventas",
    "diseno": "Diseño e ingeniería",
    "planeacion": "Planeación",
    "almacen": "Compras y almacén",
    "calidad": "Calidad",
    "lider": "Jefe de producción",
    "tecnico": "Operador",
}

OFICINA = tuple(r for r in ROLES if r != "tecnico")


def requiere(*roles):
    def _dep(user=Depends(verify_token)):
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="Tu rol no tiene permiso para esta acción")
        return user
    return _dep
