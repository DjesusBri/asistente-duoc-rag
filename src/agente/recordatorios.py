"""Persistencia por sesión. El archivo legado se conserva sin compartirlo."""
import hashlib
import json
import os
from pathlib import Path
from threading import RLock
from observabilidad.contexto import contexto

LOCK = RLock()
BASE_DIR = Path(__file__).resolve().parents[2]


def ruta_memoria():
    ctx = contexto()
    raiz = Path(ctx.get("memory_dir") or BASE_DIR / "data" / "memoria" / "sesiones")
    nombre = hashlib.sha256(ctx["session_id"].encode()).hexdigest()
    return raiz / (nombre + ".json")


def cargar_recordatorios():
    ruta = ruta_memoria()
    if not ruta.exists():
        return []
    # No sobrescribir silenciosamente un archivo corrupto.
    return json.loads(ruta.read_text(encoding="utf-8"))


def guardar_recordatorios(datos):
    ruta = ruta_memoria()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporal, ruta)
