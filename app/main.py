"""
API de Predicción Demográfica Provincial — Ecuador 2023-2035
FastAPI · Versión 1.0

Endpoints:
  GET  /                          → health check
  GET  /provincias                → lista de las 24 provincias
  GET  /pronostico/{provincia}    → serie completa 2023-2035 de una provincia
  GET  /pronostico                → todas las provincias (query params: year, provincia)
  GET  /tasas-intercensales       → comparativa 2010-2022 vs 2022-2035 por provincia
  GET  /perfil/{provincia}        → features estructurales CPV 2022 de una provincia
  GET  /ranking                   → ranking de provincias por tasa de crecimiento 2022-2035
  GET  /nacional                  → agregado nacional 2023-2035
  GET  /docs                      → Swagger UI (automático con FastAPI)
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import pandas as pd
import numpy as np
import os

# ── Inicializar app ────────────────────────────────────────────────────────────
app = FastAPI(
    title="API Demográfica Ecuador",
    description=(
        "Predicción de crecimiento poblacional provincial 2023-2035. "
        "Fuentes: CPV 2022 (INEC) + proyecciones INEC + modelo ML Ridge/JAX."
    ),
    version="1.0.0",
    contact={"name": "Equipo de Análisis Demográfico"},
)

# CORS: permite consumir la API desde cualquier frontend o herramienta
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# ── Cargar datos al arrancar (una sola vez en memoria) ────────────────────────
DATA_DIR = os.getenv("DATA_DIR", "data")

def load_data():
    df_forecast = pd.read_csv(f"{DATA_DIR}/pronostico.csv")
    df_ic       = pd.read_csv(f"{DATA_DIR}/tasas_intercensales.csv")
    df_cpv      = pd.read_csv(f"{DATA_DIR}/features_cpv.csv", index_col=0)
    df_resumen  = pd.read_csv(f"{DATA_DIR}/resumen.csv")

    # Limpiar NaN para que JSON no tenga null inesperados
    df_forecast = df_forecast.fillna(0)
    df_ic       = df_ic.fillna(0)
    df_cpv      = df_cpv.fillna(0)

    return df_forecast, df_ic, df_cpv, df_resumen

df_forecast, df_ic, df_cpv, df_resumen = load_data()
PROVINCIAS = sorted(df_forecast["provincia"].unique().tolist())


# ── Schemas de respuesta (Pydantic) ───────────────────────────────────────────
class HealthResponse(BaseModel):
    status: str
    version: str
    provincias_disponibles: int
    años_pronostico: list[int]

class PronosticoAnual(BaseModel):
    provincia: str
    year: int
    pob_inec: int
    pob_ml_mean: int
    pob_ml_p10: int
    pob_ml_p90: int
    tasa_inec: float
    tasa_ml_mean: float
    tasa_ml_p10: float
    tasa_ml_p90: float
    peso_inec: float
    peso_ml: float
    cpv_pct_nbi_2022: float
    cpv_escolaridad_2022: float

class TasaIntercensal(BaseModel):
    provincia: str
    pob_2022: int
    pob_2035_inec: int
    pob_2035_ml: int
    pob_2035_ml_p10: int
    pob_2035_ml_p90: int
    r_2010_2022: float
    r_2022_2035_inec: float
    r_2022_2035_ml: float
    r_2022_2035_ml_p10: float
    r_2022_2035_ml_p90: float

class PerfilCPV(BaseModel):
    provincia: str
    cpv_edad_media: float
    cpv_pct_jovenes: float
    cpv_pct_activos: float
    cpv_pct_mayores: float
    cpv_indice_feminidad: float
    cpv_rel_dependencia: float
    cpv_pct_urbano: float
    cpv_escolaridad_media: float
    cpv_escolaridad_std: float
    cpv_pct_sin_instruccion: float
    cpv_pct_superior: float
    cpv_tasa_analfabetismo: float
    cpv_pct_nbi: float
    cpv_tasa_ocupacion: float
    cpv_tasa_desempleo: float
    cpv_pct_discapacidad: float
    cpv_pct_migrante_interno: float
    cpv_pct_migrante_ext: float

class RankingItem(BaseModel):
    posicion: int
    provincia: str
    tasa_ml_2022_2035: float
    tasa_inec_2022_2035: float
    diferencia_vs_inec: float
    pob_2035_ml: int
    tendencia: str

class NacionalAnual(BaseModel):
    year: int
    pob_total_inec: int
    pob_total_ml: int
    pob_total_p10: int
    pob_total_p90: int
    tasa_ml_promedio: float


# ── Helper: validar nombre de provincia ───────────────────────────────────────
def get_provincia(nombre: str) -> str:
    """Busca la provincia ignorando mayúsculas/minúsculas."""
    nombre_lower = nombre.lower().strip()
    match = [p for p in PROVINCIAS if p.lower() == nombre_lower]
    if not match:
        sugerencias = [p for p in PROVINCIAS if nombre_lower in p.lower()]
        detalle = f"Sugerencias: {sugerencias}" if sugerencias else f"Provincias válidas: {PROVINCIAS}"
        raise HTTPException(
            status_code=404,
            detail=f"Provincia '{nombre}' no encontrada. {detalle}"
        )
    return match[0]


# ── ENDPOINTS ──────────────────────────────────────────────────────────────────

@app.get("/", response_model=HealthResponse, tags=["Sistema"])
def health_check():
    """
    Health check — verifica que la API está operativa y muestra metadatos básicos.
    Útil para Azure Container Apps (readiness probe).
    """
    return HealthResponse(
        status="ok",
        version="1.0.0",
        provincias_disponibles=len(PROVINCIAS),
        años_pronostico=sorted(df_forecast["year"].unique().tolist()),
    )


@app.get("/provincias", tags=["Catálogo"])
def listar_provincias():
    """
    Retorna la lista de las 24 provincias disponibles en el modelo,
    con sus nombres canónicos para usar en otros endpoints.
    """
    return {
        "total": len(PROVINCIAS),
        "provincias": PROVINCIAS,
        "nota": "Usa estos nombres exactos (o equivalentes en minúsculas) en los demás endpoints."
    }


@app.get("/pronostico/{provincia}", response_model=list[PronosticoAnual], tags=["Pronóstico"])
def pronostico_provincia(
    provincia: str,
    year_desde: int = Query(default=2023, ge=2023, le=2035, description="Año de inicio del pronóstico"),
    year_hasta: int = Query(default=2035, ge=2023, le=2035, description="Año de fin del pronóstico"),
):
    """
    Serie temporal de pronóstico 2023-2035 para **una provincia específica**.

    Retorna por cada año:
    - `pob_ml_mean`: población proyectada (blend dinámico INEC 70→40% + ML 30→60%)
    - `pob_ml_p10` / `pob_ml_p90`: intervalo de confianza 80% (Monte Carlo 1,000 runs)
    - `tasa_ml_mean`: tasa de crecimiento anual proyectada
    - `peso_inec` / `peso_ml`: pesos del blend ese año (decrecen/crecen con el tiempo)
    """
    prov_canon = get_provincia(provincia)
    df = df_forecast[
        (df_forecast["provincia"] == prov_canon) &
        (df_forecast["year"] >= year_desde) &
        (df_forecast["year"] <= year_hasta)
    ].copy()

    if df.empty:
        raise HTTPException(status_code=404, detail="Sin datos para el rango solicitado.")

    records = []
    for _, row in df.iterrows():
        records.append(PronosticoAnual(
            provincia=row["provincia"],
            year=int(row["year"]),
            pob_inec=int(row["pob_inec"]),
            pob_ml_mean=int(row["pob_ml_mean"]),
            pob_ml_p10=int(row["pob_ml_p10"]),
            pob_ml_p90=int(row["pob_ml_p90"]),
            tasa_inec=round(float(row["tasa_inec"]), 6),
            tasa_ml_mean=round(float(row["tasa_ml_mean"]), 6),
            tasa_ml_p10=round(float(row["tasa_ml_p10"]), 6),
            tasa_ml_p90=round(float(row["tasa_ml_p90"]), 6),
            peso_inec=round(float(row["peso_inec"]), 4),
            peso_ml=round(float(row["peso_ml"]), 4),
            cpv_pct_nbi_2022=round(float(row["cpv_pct_nbi_2022"]), 4),
            cpv_escolaridad_2022=round(float(row["cpv_escolaridad_2022"]), 4),
        ))
    return records


@app.get("/pronostico", response_model=list[PronosticoAnual], tags=["Pronóstico"])
def pronostico_filtrado(
    provincia: Optional[str] = Query(default=None, description="Filtrar por provincia (opcional)"),
    year: Optional[int] = Query(default=None, ge=2023, le=2035, description="Filtrar por año específico"),
):
    """
    Pronóstico completo con filtros opcionales por provincia y/o año.
    Sin parámetros retorna **todas las provincias y todos los años** (312 registros).

    Ejemplos:
    - `/pronostico?year=2030` → todas las provincias en 2030
    - `/pronostico?provincia=Guayas&year=2027` → Guayas en 2027
    """
    df = df_forecast.copy()

    if provincia:
        prov_canon = get_provincia(provincia)
        df = df[df["provincia"] == prov_canon]

    if year:
        df = df[df["year"] == year]

    if df.empty:
        raise HTTPException(status_code=404, detail="Sin datos para los filtros aplicados.")

    records = []
    for _, row in df.iterrows():
        records.append(PronosticoAnual(
            provincia=row["provincia"],
            year=int(row["year"]),
            pob_inec=int(row["pob_inec"]),
            pob_ml_mean=int(row["pob_ml_mean"]),
            pob_ml_p10=int(row["pob_ml_p10"]),
            pob_ml_p90=int(row["pob_ml_p90"]),
            tasa_inec=round(float(row["tasa_inec"]), 6),
            tasa_ml_mean=round(float(row["tasa_ml_mean"]), 6),
            tasa_ml_p10=round(float(row["tasa_ml_p10"]), 6),
            tasa_ml_p90=round(float(row["tasa_ml_p90"]), 6),
            peso_inec=round(float(row["peso_inec"]), 4),
            peso_ml=round(float(row["peso_ml"]), 4),
            cpv_pct_nbi_2022=round(float(row["cpv_pct_nbi_2022"]), 4),
            cpv_escolaridad_2022=round(float(row["cpv_escolaridad_2022"]), 4),
        ))

    return records


@app.get("/tasas-intercensales", response_model=list[TasaIntercensal], tags=["Análisis"])
def tasas_intercensales(
    provincia: Optional[str] = Query(default=None, description="Filtrar por provincia (opcional)"),
    ordenar_por: str = Query(default="r_2022_2035_ml", description="Campo para ordenar resultados"),
    descendente: bool = Query(default=True, description="Orden descendente"),
):
    """
    Tasas de crecimiento intercensales por provincia.
    Compara el período **observado 2010-2022** contra el **proyectado 2022-2035**
    usando tanto la proyección INEC como el modelo ML.

    Útil para identificar qué provincias aceleran o desaceleran su crecimiento.
    """
    df = df_ic.copy()

    if provincia:
        prov_canon = get_provincia(provincia)
        df = df[df["provincia"] == prov_canon]

    if ordenar_por in df.columns:
        df = df.sort_values(ordenar_por, ascending=not descendente)

    records = []
    for _, row in df.iterrows():
        records.append(TasaIntercensal(
            provincia=row["provincia"],
            pob_2022=int(row["pob_2022"]),
            pob_2035_inec=int(row["pob_2035_inec"]),
            pob_2035_ml=int(row["pob_2035_ml"]),
            pob_2035_ml_p10=int(row["pob_2035_ml_p10"]),
            pob_2035_ml_p90=int(row["pob_2035_ml_p90"]),
            r_2010_2022=round(float(row["r_2010_2022"]), 6),
            r_2022_2035_inec=round(float(row["r_2022_2035_inec"]), 6),
            r_2022_2035_ml=round(float(row["r_2022_2035_ml"]), 6),
            r_2022_2035_ml_p10=round(float(row["r_2022_2035_ml_p10"]), 6),
            r_2022_2035_ml_p90=round(float(row["r_2022_2035_ml_p90"]), 6),
        ))
    return records


@app.get("/perfil/{provincia}", response_model=PerfilCPV, tags=["Análisis"])
def perfil_provincia(provincia: str):
    """
    Perfil demográfico estructural de una provincia según el **Censo CPV 2022**.

    Incluye 18 indicadores: edad media, escolaridad, NBI, urbanidad,
    fecundidad, discapacidad, migración y actividad económica.
    Estos son los features que el modelo usa para el período 2023-2035.
    """
    prov_canon = get_provincia(provincia)

    if prov_canon not in df_cpv.index:
        raise HTTPException(
            status_code=404,
            detail=f"Perfil CPV no disponible para '{prov_canon}'."
        )

    row = df_cpv.loc[prov_canon]
    return PerfilCPV(
        provincia=prov_canon,
        cpv_edad_media=round(float(row["cpv_edad_media"]), 2),
        cpv_pct_jovenes=round(float(row["cpv_pct_jovenes"]), 4),
        cpv_pct_activos=round(float(row["cpv_pct_activos"]), 4),
        cpv_pct_mayores=round(float(row["cpv_pct_mayores"]), 4),
        cpv_indice_feminidad=round(float(row["cpv_indice_feminidad"]), 4),
        cpv_rel_dependencia=round(float(row["cpv_rel_dependencia"]), 4),
        cpv_pct_urbano=round(float(row["cpv_pct_urbano"]), 4),
        cpv_escolaridad_media=round(float(row["cpv_escolaridad_media"]), 4),
        cpv_escolaridad_std=round(float(row["cpv_escolaridad_std"]), 4),
        cpv_pct_sin_instruccion=round(float(row["cpv_pct_sin_instruccion"]), 4),
        cpv_pct_superior=round(float(row["cpv_pct_superior"]), 4),
        cpv_tasa_analfabetismo=round(float(row["cpv_tasa_analfabetismo"]), 4),
        cpv_pct_nbi=round(float(row["cpv_pct_nbi"]), 4),
        cpv_tasa_ocupacion=round(float(row["cpv_tasa_ocupacion"]), 4),
        cpv_tasa_desempleo=round(float(row["cpv_tasa_desempleo"]), 4),
        cpv_pct_discapacidad=round(float(row["cpv_pct_discapacidad"]), 4),
        cpv_pct_migrante_interno=round(float(row["cpv_pct_migrante_interno"]), 4),
        cpv_pct_migrante_ext=round(float(row["cpv_pct_migrante_ext"]), 4),
    )


@app.get("/ranking", response_model=list[RankingItem], tags=["Análisis"])
def ranking_provincias(
    top: int = Query(default=24, ge=1, le=24, description="Número de provincias a retornar"),
):
    """
    Ranking de las 24 provincias ordenadas de mayor a menor tasa de crecimiento
    proyectada para el período **2022-2035** según el modelo ML.

    Útil para identificar las provincias de mayor y menor dinamismo demográfico.
    """
    df = df_ic.sort_values("r_2022_2035_ml", ascending=False).head(top).copy()

    records = []
    for i, (_, row) in enumerate(df.iterrows(), start=1):
        diff = float(row["r_2022_2035_ml"]) - float(row["r_2022_2035_inec"])
        tendencia = "▲ Crecimiento" if float(row["pob_2035_ml"]) > float(row["pob_2022"]) else "▼ Declive"
        records.append(RankingItem(
            posicion=i,
            provincia=row["provincia"],
            tasa_ml_2022_2035=round(float(row["r_2022_2035_ml"]), 6),
            tasa_inec_2022_2035=round(float(row["r_2022_2035_inec"]), 6),
            diferencia_vs_inec=round(diff, 6),
            pob_2035_ml=int(row["pob_2035_ml"]),
            tendencia=tendencia,
        ))
    return records


@app.get("/nacional", response_model=list[NacionalAnual], tags=["Análisis"])
def agregado_nacional(
    year_desde: int = Query(default=2023, ge=2023, le=2035),
    year_hasta: int = Query(default=2035, ge=2023, le=2035),
):
    """
    Agregado nacional por año: suma de las 24 provincias.

    Retorna la población total proyectada a nivel Ecuador con banda de confianza
    y la tasa de crecimiento promedio ponderada por tamaño de provincia.
    """
    records = []
    for yr in range(year_desde, year_hasta + 1):
        df_yr = df_forecast[df_forecast["year"] == yr]
        if df_yr.empty:
            continue

        pob_inec  = int(df_yr["pob_inec"].sum())
        pob_ml    = int(df_yr["pob_ml_mean"].sum())
        pob_p10   = int(df_yr["pob_ml_p10"].sum())
        pob_p90   = int(df_yr["pob_ml_p90"].sum())

        # Tasa promedio ponderada por población ML
        tasa_pond = float(
            (df_yr["tasa_ml_mean"] * df_yr["pob_ml_mean"]).sum()
            / df_yr["pob_ml_mean"].sum()
        )

        records.append(NacionalAnual(
            year=yr,
            pob_total_inec=pob_inec,
            pob_total_ml=pob_ml,
            pob_total_p10=pob_p10,
            pob_total_p90=pob_p90,
            tasa_ml_promedio=round(tasa_pond, 6),
        ))
    return records
