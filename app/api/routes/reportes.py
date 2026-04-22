from fastapi import APIRouter, HTTPException, Header
import pandas as pd
from typing import Optional
from app.db.session import get_connection
from app.schemas.reportes import ConsumoMensualResponse, ReporteFiltros

router = APIRouter(prefix="/reportes", tags=["Reportes"])

# ============================================================
# TOKENS Y AUTENTICACIÓN
# ============================================================

# Diccionario simple para almacenar tokens activos
active_tokens = {}

def verify_token(api_key: Optional[str] = Header(None, alias="api-key")):
    """Verifica que el token sea válido y esté activo"""
    if not api_key:
        raise HTTPException(status_code=403, detail="Se requiere autenticación")
    
    if api_key not in active_tokens:
        raise HTTPException(status_code=403, detail="Token inválido o expirado")
    
    return api_key

def add_token(token: str, user_info: dict):
    """Agrega un token a la lista de activos"""
    active_tokens[token] = user_info

def remove_token(token: str):
    """Elimina un token de la lista de activos"""
    if token in active_tokens:
        del active_tokens[token]

# ============================================================
# ENDPOINTS EXISTENTES
# ============================================================

@router.post("/consumo-mensual", response_model=list[ConsumoMensualResponse])
def consumo_mensual(
    filtros: ReporteFiltros,
    api_key: Optional[str] = Header(None, alias="api-key")
):
    """
    Endpoint para obtener el consumo mensual de materiales
    Requiere autenticación mediante api-key header
    """
    # Verificar autenticación
    if not api_key:
        raise HTTPException(status_code=403, detail="Se requiere autenticación. Por favor, inicie sesión.")
    
    if api_key not in active_tokens:
        raise HTTPException(status_code=403, detail="Sesión inválida o expirada. Por favor, inicie sesión nuevamente.")
    
    conn = get_connection()
    
    try:
        query = """
        SELECT 
            YEAR(MM.Fecha) AS anio,
            MONTH(MM.Fecha) AS mes,
            SUM(D.Cantidad_Salida) AS total_cantidad,
            SUM(D.Cantidad_Salida * D.Costo_Unitario) AS total_costo
        FROM RefMovi_MaterielesDetalle D
        INNER JOIN RefMovi_MaterialesMaster MM ON D.Id_MoviMaterialesMaster = MM.Id_MoviMaterialesMaster
        WHERE D.Cancelado = 0
          AND D.Id_Almacen = %(almacen_id)s
          AND D.Cantidad_Salida > 0
          AND MM.Id_ConceptoMovim = 11
          AND MM.Fecha >= %(fecha_inicial)s
          AND MM.Fecha <= DATEADD(DAY, 1, %(fecha_final)s)
        GROUP BY YEAR(MM.Fecha), MONTH(MM.Fecha)
        ORDER BY YEAR(MM.Fecha), MONTH(MM.Fecha)
        """
        
        params = {
            'almacen_id': filtros.almacen_id,
            'fecha_inicial': filtros.fecha_inicial.strftime('%Y-%m-%d'),
            'fecha_final': filtros.fecha_final.strftime('%Y-%m-%d')
        }
        
        df = pd.read_sql(query, conn, params=params)
        
        if df.empty:
            return []
        
        result = []
        for _, row in df.iterrows():
            result.append(ConsumoMensualResponse(
                anio=int(row['anio']),
                mes=int(row['mes']),
                total_cantidad=float(row['total_cantidad']),
                total_costo=float(row['total_costo'])
            ))
        
        return result
        
    except Exception as e:
        print(f"Error en consulta: {e}")
        raise HTTPException(status_code=500, detail=f"Error en consulta: {str(e)}")
    finally:
        conn.close()


@router.get("/almacenes")
def get_almacenes(api_key: Optional[str] = Header(None, alias="api-key")):
    """
    Obtiene la lista de almacenes disponibles
    """
    if not api_key or api_key not in active_tokens:
        raise HTTPException(status_code=403, detail="Se requiere autenticación")
    
    conn = get_connection()
    
    try:
        query = """
        SELECT DISTINCT 
            D.Id_Almacen as id,
            A.Nombre as nombre
        FROM RefMovi_MaterielesDetalle D
        INNER JOIN Cat_Almacenes A ON D.Id_Almacen = A.Id_Almacen
        WHERE D.Cancelado = 0
        ORDER BY A.Nombre
        """
        
        df = pd.read_sql(query, conn)
        
        if df.empty:
            return []
        
        result = []
        for _, row in df.iterrows():
            result.append({
                "id": int(row['id']),
                "nombre": row['nombre']
            })
        
        return result
        
    except Exception as e:
        print(f"Error al obtener almacenes: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
    finally:
        conn.close()


@router.get("/resumen-general")
def resumen_general(
    fecha_inicial: str,
    fecha_final: str,
    api_key: Optional[str] = Header(None, alias="api-key")
):
    """
    Obtiene un resumen general de consumo para el dashboard
    """
    if not api_key or api_key not in active_tokens:
        raise HTTPException(status_code=403, detail="Se requiere autenticación")
    
    conn = get_connection()
    
    try:
        query = """
        SELECT 
            SUM(D.Cantidad_Salida) AS total_cantidad,
            SUM(D.Cantidad_Salida * D.Costo_Unitario) AS total_costo,
            COUNT(DISTINCT D.Id_Almacen) AS total_almacenes,
            COUNT(DISTINCT D.Id_Material) AS total_materiales
        FROM RefMovi_MaterielesDetalle D
        INNER JOIN RefMovi_MaterialesMaster MM ON D.Id_MoviMaterialesMaster = MM.Id_MoviMaterialesMaster
        WHERE D.Cancelado = 0
          AND D.Cantidad_Salida > 0
          AND MM.Id_ConceptoMovim = 11
          AND MM.Fecha >= %(fecha_inicial)s
          AND MM.Fecha <= DATEADD(DAY, 1, %(fecha_final)s)
        """
        
        params = {
            'fecha_inicial': fecha_inicial,
            'fecha_final': fecha_final
        }
        
        df = pd.read_sql(query, conn, params=params)
        
        if df.empty or df.iloc[0]['total_cantidad'] is None:
            return {
                "total_cantidad": 0,
                "total_costo": 0,
                "total_almacenes": 0,
                "total_materiales": 0
            }
        
        return {
            "total_cantidad": float(df.iloc[0]['total_cantidad']),
            "total_costo": float(df.iloc[0]['total_costo']),
            "total_almacenes": int(df.iloc[0]['total_almacenes']),
            "total_materiales": int(df.iloc[0]['total_materiales'])
        }
        
    except Exception as e:
        print(f"Error en resumen general: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
    finally:
        conn.close()


# ============================================================
# NUEVOS ENDPOINTS
# ============================================================
@router.post("/compras-mensuales")
def compras_mensuales(
    filtros: ReporteFiltros,
    api_key: Optional[str] = Header(None, alias="api-key")
):
    """
    Endpoint para obtener las compras mensuales (entradas por compra)
    Id_ConceptoMovim = 1
    """
    if not api_key or api_key not in active_tokens:
        raise HTTPException(status_code=403, detail="Se requiere autenticación")
    
    conn = get_connection()
    
    try:
        query = """
        SELECT 
            YEAR(MM.Fecha) AS anio,
            MONTH(MM.Fecha) AS mes,
            SUM(D.Cantidad_Entrada) AS total_cantidad,
            SUM(D.Cantidad_Entrada * D.Costo_Unitario) AS total_costo
        FROM RefMovi_MaterielesDetalle D
        INNER JOIN RefMovi_MaterialesMaster MM ON D.Id_MoviMaterialesMaster = MM.Id_MoviMaterialesMaster
        WHERE D.Cancelado = 0
          AND D.Id_Almacen = %(almacen_id)s
          AND D.Cantidad_Entrada > 0
          AND MM.Id_ConceptoMovim = 1
          AND MM.Fecha >= %(fecha_inicial)s
          AND MM.Fecha <= DATEADD(DAY, 1, %(fecha_final)s)
        GROUP BY YEAR(MM.Fecha), MONTH(MM.Fecha)
        ORDER BY YEAR(MM.Fecha), MONTH(MM.Fecha)
        """
        
        params = {
            'almacen_id': filtros.almacen_id,
            'fecha_inicial': filtros.fecha_inicial.strftime('%Y-%m-%d'),
            'fecha_final': filtros.fecha_final.strftime('%Y-%m-%d')
        }
        
        df = pd.read_sql(query, conn, params=params)
        
        if df.empty:
            return []
        
        result = []
        for _, row in df.iterrows():
            result.append({
                "anio": int(row['anio']),
                "mes": int(row['mes']),
                "total_cantidad": float(row['total_cantidad']),
                "total_costo": float(row['total_costo'])
            })
        
        return result
        
    except Exception as e:
        print(f"Error en compras_mensuales: {e}")
        raise HTTPException(status_code=500, detail=f"Error en consulta: {str(e)}")
    finally:
        conn.close()

@router.post("/patron-consumo")
def patron_consumo(
    filtros: ReporteFiltros,
    api_key: Optional[str] = Header(None, alias="api-key")
):
    """
    Reporte de patrón de consumo - ordenado por cantidad consumida
    """
    if not api_key or api_key not in active_tokens:
        raise HTTPException(status_code=403, detail="Se requiere autenticación")
    
    conn = get_connection()
    
    try:
        query = """
        DECLARE @FechaInicio DATETIME = %(fecha_inicial)s;
        DECLARE @FechaFin DATETIME = DATEADD(DAY, 1, %(fecha_final)s);
        DECLARE @IdAlmacen INT = %(almacen_id)s;
        DECLARE @IdSalidaConsumo INT = 11;
        
        SELECT 
            d.Clave_Material,
            ISNULL(MAT.descripcion, 'S/D') AS MATERIAL,
            ISNULL(SUM(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN d.Cantidad_Salida ELSE 0 END), 0) AS Total_Consumo,
            ISNULL(SUM(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN d.Cantidad_Salida * d.Costo_Unitario ELSE 0 END), 0) AS Costo_Total,
            ISNULL(COUNT(DISTINCT CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN YEAR(MM.Fecha) * 100 + MONTH(MM.Fecha) ELSE NULL END), 0) AS Meses_Activos,
            CASE 
                WHEN ISNULL(COUNT(DISTINCT CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN YEAR(MM.Fecha) * 100 + MONTH(MM.Fecha) ELSE NULL END), 0) > 0
                THEN ISNULL(SUM(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN d.Cantidad_Salida ELSE 0 END), 0) * 1.0 / 
                     ISNULL(COUNT(DISTINCT CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN YEAR(MM.Fecha) * 100 + MONTH(MM.Fecha) ELSE NULL END), 1)
                ELSE 0
            END AS Promedio_Mensual
        FROM dbo.RefMovi_MaterielesDetalle d
        INNER JOIN dbo.RefMovi_MaterialesMaster MM ON d.Id_MoviMaterialesMaster = MM.Id_MoviMaterialesMaster
        LEFT JOIN dbo.Cat_Materiales MAT ON MAT.Id_Material = d.Id_Material
        WHERE d.Id_Almacen = @IdAlmacen
          AND d.Cancelado = 0
          AND MM.Fecha BETWEEN @FechaInicio AND @FechaFin
        GROUP BY d.Clave_Material, MAT.descripcion
        HAVING ISNULL(SUM(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN d.Cantidad_Salida ELSE 0 END), 0) > 0
        ORDER BY Total_Consumo DESC
        """
        
        params = {
            'fecha_inicial': filtros.fecha_inicial.strftime('%Y-%m-%d'),
            'fecha_final': filtros.fecha_final.strftime('%Y-%m-%d'),
            'almacen_id': filtros.almacen_id
        }
        
        df = pd.read_sql(query, conn, params=params)
        
        if df.empty:
            return []
        
        result = df.to_dict('records')
        return result
        
    except Exception as e:
        print(f"Error en patron_consumo: {e}")
        raise HTTPException(status_code=500, detail=f"Error en consulta: {str(e)}")
    finally:
        conn.close()
# ============================================================
# NUEVOS ENDPOINTS
# ============================================================

@router.post("/productos-ultima-compra")
def productos_ultima_compra(
    filtros: ReporteFiltros,
    api_key: Optional[str] = Header(None, alias="api-key")
):
    """
    Reporte de productos cuya última compra fue en el período seleccionado
    y no han tenido salidas por consumo después de esa compra
    
    Conceptos:
    - Id_ConceptoMovim = 1: Entrada por Compra
    - Id_ConceptoMovim = 11: Salida por Consumo
    """
    # Verificar autenticación
    if not api_key or api_key not in active_tokens:
        raise HTTPException(status_code=403, detail="Se requiere autenticación")
    
    conn = get_connection()
    
    try:
        query = """
        DECLARE @FechaInicio DATETIME = %(fecha_inicial)s;
        DECLARE @FechaFin DATETIME = DATEADD(DAY, 1, %(fecha_final)s);
        DECLARE @IdAlmacen INT = %(almacen_id)s;
        DECLARE @IdEntradaCompra INT = 1;
        DECLARE @IdSalidaConsumo INT = 11;
        
        SELECT 
            d.Clave_Material,
            MAT.descripcion AS MATERIAL,
            ISNULL((SELECT SUM(Cantidad_Entrada) - SUM(Cantidad_Salida) 
                FROM dbo.RefMovi_MaterielesDetalle d2 
                INNER JOIN dbo.RefMovi_MaterialesMaster MM2 ON d2.Id_MoviMaterialesMaster = MM2.Id_MoviMaterialesMaster 
                WHERE d2.Id_Material = d.Id_Material 
                  AND d2.Id_Almacen = @IdAlmacen 
                  AND d2.Cancelado = 0 
                  AND MM2.Fecha < @FechaInicio), 0) AS Inventario_Inicial,
            SUM(CASE WHEN MM.Id_ConceptoMovim = @IdEntradaCompra THEN d.Cantidad_Entrada ELSE 0 END) AS Total_Entradas_Periodo,
            SUM(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN d.Cantidad_Salida ELSE 0 END) AS Total_Salidas_Periodo,
            ISNULL(EX.Existencia, 0) AS Existencia_Actual,
            ISNULL((SELECT TOP 1 d2.Cantidad_Entrada 
                FROM dbo.RefMovi_MaterielesDetalle d2 
                INNER JOIN dbo.RefMovi_MaterialesMaster MM2 ON d2.Id_MoviMaterialesMaster = MM2.Id_MoviMaterialesMaster 
                WHERE d2.Id_Material = d.Id_Material 
                  AND d2.Id_Almacen = @IdAlmacen 
                  AND d2.Cancelado = 0 
                  AND d2.Cantidad_Entrada > 0 
                  AND MM2.Id_ConceptoMovim = @IdEntradaCompra 
                  AND MM2.Fecha BETWEEN @FechaInicio AND @FechaFin 
                ORDER BY MM2.Fecha DESC, d2.Id_MoviMaterialesDetalle DESC), 0) AS Cantidad_Ultima_Entrada,
            ISNULL(EX.CostoUltimo, 0) AS Costo_Ultimo,
            ISNULL(EX.CostoPromedio, 0) AS Costo_Promedio,
            ISNULL(EX.Valor, 0) AS Valor_Total_Inventario,
            MIN(CASE WHEN MM.Id_ConceptoMovim = @IdEntradaCompra THEN MM.Fecha ELSE NULL END) AS Primera_Entrada,
            MAX(CASE WHEN MM.Id_ConceptoMovim = @IdEntradaCompra THEN MM.Fecha ELSE NULL END) AS Fecha_Ultima_Compra,
            MAX(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN MM.Fecha ELSE NULL END) AS Fecha_Ultima_Salida,
            DATEDIFF(DAY, MAX(CASE WHEN MM.Id_ConceptoMovim = @IdEntradaCompra THEN MM.Fecha ELSE NULL END), @FechaFin) AS Dias_Sin_Movimiento,
            CASE 
                WHEN SUM(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN d.Cantidad_Salida ELSE 0 END) = 0 
                THEN 'No ha tenido salidas por consumo en el periodo'
                WHEN MAX(CASE WHEN MM.Id_ConceptoMovim = @IdEntradaCompra THEN MM.Fecha ELSE NULL END) > 
                     MAX(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN MM.Fecha ELSE NULL END) 
                THEN CONCAT('Tuvo ', CAST(SUM(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN d.Cantidad_Salida ELSE 0 END) AS VARCHAR), 
                           ' salida(s) por consumo ANTES de la ultima compra')
                ELSE 'La ultima salida por consumo fue despues de la ultima compra'
            END AS Explicacion
        FROM dbo.RefMovi_MaterielesDetalle d
        INNER JOIN dbo.RefMovi_MaterialesMaster MM ON d.Id_MoviMaterialesMaster = MM.Id_MoviMaterialesMaster
        LEFT JOIN dbo.RefMovi_ExistenciasYValuacion EX 
            ON EX.Id_Material = d.Id_Material AND EX.Id_Almacen = @IdAlmacen
        LEFT JOIN dbo.Cat_Materiales MAT ON MAT.Id_Material = d.Id_Material
        WHERE d.Id_Almacen = @IdAlmacen
          AND d.Cancelado = 0
          AND MM.Fecha BETWEEN @FechaInicio AND @FechaFin
          AND (d.Cantidad_Entrada > 0 OR d.Cantidad_Salida > 0)
        GROUP BY d.Id_Material, d.Clave_Material, MAT.Descripcion, EX.Existencia,
                 EX.CostoUltimo, EX.CostoPromedio, EX.Valor
        HAVING MAX(CASE WHEN MM.Id_ConceptoMovim = @IdEntradaCompra THEN MM.Fecha ELSE NULL END) IS NOT NULL
           AND (MAX(CASE WHEN MM.Id_ConceptoMovim = @IdEntradaCompra THEN MM.Fecha ELSE NULL END) > 
                MAX(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN MM.Fecha ELSE NULL END)
                OR MAX(CASE WHEN MM.Id_ConceptoMovim = @IdSalidaConsumo THEN MM.Fecha ELSE NULL END) IS NULL)
        ORDER BY MAX(CASE WHEN MM.Id_ConceptoMovim = @IdEntradaCompra THEN MM.Fecha ELSE NULL END) ASC
        """
        
        params = {
            'fecha_inicial': filtros.fecha_inicial.strftime('%Y-%m-%d'),
            'fecha_final': filtros.fecha_final.strftime('%Y-%m-%d'),
            'almacen_id': filtros.almacen_id
        }
        
        df = pd.read_sql(query, conn, params=params)
        
        if df.empty:
            return []
        
        result = df.to_dict('records')
        return result
        
    except Exception as e:
        print(f"Error en productos_ultima_compra: {e}")
        raise HTTPException(status_code=500, detail=f"Error en consulta: {str(e)}")
    finally:
        conn.close()


# ============================================================
# DEBUG
# ============================================================

print(f"🔑 active_tokens inicializado: {active_tokens}")
print(f"📊 Endpoints disponibles en /reportes:")
print(f"   - POST /consumo-mensual")
print(f"   - GET /almacenes")
print(f"   - GET /resumen-general")
print(f"   - POST /productos-ultima-compra (NUEVO)")