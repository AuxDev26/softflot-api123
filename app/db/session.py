import pymssql
from app.core.config import settings

def get_connection():
    """Retorna una conexión a la base de datos"""
    try:
        conn = pymssql.connect(
            server=settings.DB_SERVER,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            database=settings.DB_NAME
        )
        return conn
    except Exception as e:
        print(f"Error de conexión a BD: {e}")
        raise