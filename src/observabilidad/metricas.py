import json
from collections import Counter
from pathlib import Path

import pandas as pd
from seguridad.sanitizacion import sanitizar
import os


BASE_DIR = Path(__file__).resolve().parents[2]

LOG_FILE = (
    BASE_DIR
    / "data"
    / "logs"
    / "ejecuciones.jsonl"
)


# =========================================================
# CARGAR LOGS
# =========================================================

def cargar_logs():

    if not LOG_FILE.exists():
        return pd.DataFrame()

    registros = []

    with open(
        LOG_FILE,
        "r",
        encoding="utf-8"
    ) as archivo:

        for linea in archivo:

            linea = linea.strip()

            if not linea:
                continue

            try:

                registros.append(
                    json.loads(
                        linea
                    )
                )

            except json.JSONDecodeError:
                continue


    if not registros:
        return pd.DataFrame()


    df = pd.DataFrame(
        registros
    )

    if 'consulta' in df:
        df['consulta'] = df['consulta'].map(sanitizar) if os.getenv('LOG_QUERIES', 'false').lower() == 'true' else '[CONSULTA_OMITIDA]'


    if "timestamp" in df.columns:

        df["timestamp"] = pd.to_datetime(
            df["timestamp"],
            errors="coerce", utc=True, format='mixed'
        )


    return df


# =========================================================
# CALCULAR MÉTRICAS
# =========================================================

def calcular_metricas():

    df = cargar_logs()


    if df.empty:

        return {
            "total_consultas": 0,
            "exitos": 0,
            "errores": 0,
            "tasa_exito": 0,
            "tasa_error": 0,
            "latencia_promedio_ms": 0,
            "latencia_maxima_ms": 0,
            "sesiones": 0,
            "herramientas": {},
            "cache_hits": 0,
            "cache_misses": 0,
            "tasa_cache": 0,
            "llamadas_llm_evitadas": 0,
        }


    total = len(
        df
    )


    exitos = len(
        df[
            df["estado"]
            == "success"
        ]
    )


    errores = len(
        df[
            df["estado"]
            == "error"
        ]
    )


    tasa_exito = (
        exitos
        / total
        * 100
        if total > 0
        else 0
    )


    tasa_error = (
        errores
        / total
        * 100
        if total > 0
        else 0
    )


    latencia_promedio = (
        df[
            "latencia_ms"
        ].mean()
        if "latencia_ms"
        in df.columns
        else 0
    )


    latencia_maxima = (
        df[
            "latencia_ms"
        ].max()
        if "latencia_ms"
        in df.columns
        else 0
    )


    sesiones = (
        df[
            "session_id"
        ].nunique()
        if "session_id"
        in df.columns
        else 0
    )


    # =====================================================
    # TOOLS
    # =====================================================

    contador_tools = Counter()


    if "herramientas" in df.columns:

        for herramientas in df[
            "herramientas"
        ]:

            if isinstance(
                herramientas,
                list
            ):

                contador_tools.update(
                    herramientas
                )


    # =====================================================
    # CACHE
    # =====================================================

    cache_hits = 0


    if "cache_hit" in df.columns:

        cache_hits = int(
            (
                df[
                    "cache_hit"
                ]
                == True
            ).sum()
        )


    cache_misses = int((df['cache_status'] == 'miss').sum()) if 'cache_status' in df else total - cache_hits


    tasa_cache = (
        cache_hits
        / total
        * 100
        if total > 0
        else 0
    )


    return {
        "total_consultas": total,
        "exitos": exitos,
        "errores": errores,
        "tasa_exito": tasa_exito,
        "tasa_error": tasa_error,
        "latencia_promedio_ms": latencia_promedio,
        "latencia_maxima_ms": latencia_maxima,
        "sesiones": sesiones,
        "herramientas": dict(
            contador_tools
        ),
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
        "tasa_cache": tasa_cache,
        "llamadas_llm_evitadas": cache_hits,
    }
