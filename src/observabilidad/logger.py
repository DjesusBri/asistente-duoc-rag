import json
from datetime import datetime
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

LOG_DIR = BASE_DIR / "data" / "logs"
LOG_FILE = LOG_DIR / "ejecuciones.jsonl"

LOG_DIR.mkdir(
    parents=True,
    exist_ok=True
)


def registrar_evento(
    session_id,
    trace_id,
    consulta,
    latencia_ms,
    estado="success",
    error=None,
    herramientas=None,
    modelo=None,
    cache_hit=False,
    similitud_cache=None
):

    evento = {
        "timestamp": datetime.now().isoformat(),
        "session_id": session_id,
        "trace_id": trace_id,
        "consulta": consulta,
        "latencia_ms": round(
            latencia_ms,
            2
        ),
        "estado": estado,
        "herramientas": herramientas or [],
        "modelo": modelo,
        "cache_hit": cache_hit,
        "similitud_cache": similitud_cache,
        "error": error
    }

    with open(
        LOG_FILE,
        "a",
        encoding="utf-8"
    ) as archivo:

        archivo.write(
            json.dumps(
                evento,
                ensure_ascii=False
            )
            + "\n"
        )

    return evento