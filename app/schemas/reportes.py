from pydantic import BaseModel
from datetime import date

class ReporteFiltros(BaseModel):
    fecha_inicial: date
    fecha_final: date
    almacen_id: int = 3

class ConsumoMensualResponse(BaseModel):
    anio: int
    mes: int
    total_cantidad: float
    total_costo: float