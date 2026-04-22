import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    DB_SERVER: str = "cuauhtemoc.database.windows.net"
    DB_NAME: str = "HGO_SoftFlotDatos5"
    DB_USER: str = "AdminCuauhtemoc"
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")
    API_KEY: str = os.getenv("API_KEY", "mi-api-key-secreta-123")  # Token simple
    
settings = Settings()