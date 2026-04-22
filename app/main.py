from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import reportes, auth

app = FastAPI(
    title="SoftFlot API",
    description="API para reportes de inventario",
    version="2.0.0"
)

# Configuración CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Incluir routers
app.include_router(reportes.router)
app.include_router(auth.router)

@app.get("/")
def root():
    return {"message": "SoftFlot API funcionando"}

@app.get("/health")
def health():
    return {"status": "ok", "message": "API is running"}