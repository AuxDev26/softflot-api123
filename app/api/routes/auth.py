from fastapi import APIRouter, HTTPException, status, Header
from pydantic import BaseModel
from typing import Optional
import pymssql
from app.db.session import get_connection
import hashlib
import secrets
from app.api.routes.reportes import add_token, remove_token

router = APIRouter(prefix="/auth", tags=["Authentication"])

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    success: bool
    message: str
    token: Optional[str] = None
    user_info: Optional[dict] = None

def verify_password(input_password: str, stored_password: str) -> bool:
    """
    Verifica la contraseña contra el formato de SoftFlot
    """
    input_password = input_password.strip()
    stored_password = stored_password.strip()
    
    # Comparación directa (texto plano)
    if input_password == stored_password:
        return True
    
    # Comparación sin importar mayúsculas/minúsculas
    if input_password.upper() == stored_password.upper():
        return True
    
    # Si parece hash MD5
    if len(stored_password) == 32:
        if hashlib.md5(input_password.encode()).hexdigest().upper() == stored_password.upper():
            return True
    
    return False

@router.post("/login", response_model=LoginResponse)
def login(request: LoginRequest):
    conn = get_connection()
    
    try:
        cursor = conn.cursor(as_dict=True)
        
        query = """
        SELECT 
            Id_Usuario,
            Nombre,
            SPasword,
            Administrador,
            SesionActiva,
            Id_Empleado
        FROM Usuarios
        WHERE Nombre = %s
        """
        
        cursor.execute(query, (request.username,))
        user = cursor.fetchone()
        
        if not user:
            return LoginResponse(
                success=False,
                message="Usuario no encontrado"
            )
        
        # Verificar contraseña
        if not verify_password(request.password, user['SPasword']):
            return LoginResponse(
                success=False,
                message="Contraseña incorrecta"
            )
        
        # Credenciales correctas - generar token
        token = secrets.token_urlsafe(32)
        
        # Determinar rol
        rol = "admin" if user.get('Administrador') else "usuario"
        
        # Mensaje de advertencia si el usuario está inactivo en SoftFlot
        mensaje = "Login exitoso"
        if user.get('SesionActiva') == 0:
            mensaje = "Login exitoso (Nota: Usuario inactivo en SoftFlot, pero se permite acceso al reporteador)"
        
        user_info = {
            "id": user['Id_Usuario'],
            "username": user['Nombre'],
            "nombre_completo": user['Nombre'],
            "rol": rol,
            "activo_softflot": bool(user.get('SesionActiva', 0))
        }
        
        # Registrar token en la lista de activos
        add_token(token, user_info)
        
        return LoginResponse(
            success=True,
            message=mensaje,
            token=token,
            user_info=user_info
        )
        
    except Exception as e:
        print(f"Error detallado: {e}")
        raise HTTPException(status_code=500, detail=f"Error en autenticación: {str(e)}")
    finally:
        conn.close()

@router.post("/logout")
def logout(api_key: Optional[str] = Header(None, alias="api-key")):
    """Cierra la sesión y elimina el token"""
    if api_key:
        remove_token(api_key)
    return {"success": True, "message": "Sesión cerrada correctamente"}

@router.get("/usuarios")
def get_usuarios():
    """Endpoint para debug - ver qué usuarios existen (solo lectura)"""
    conn = get_connection()
    try:
        cursor = conn.cursor(as_dict=True)
        cursor.execute("""
            SELECT 
                Id_Usuario, 
                Nombre, 
                SesionActiva,
                Administrador
            FROM Usuarios 
            ORDER BY Nombre
        """)
        users = cursor.fetchall()
        return {
            "total": len(users),
            "usuarios": users
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()