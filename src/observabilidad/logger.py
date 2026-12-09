import json
import os
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from seguridad.sanitizacion import sanitizar

LOG_FILE = Path(__file__).resolve().parents[2] / 'data' / 'logs' / 'ejecuciones.jsonl'
LOCK = RLock()


def registrar_evento(session_id, trace_id, consulta, latencia_ms, estado='success', error=None,
                     herramientas=None, modelo=None, cache_hit=False, similitud_cache=None, **detalles):
    evento = dict(timestamp=datetime.now(timezone.utc).isoformat(), session_id=session_id,
                  trace_id=trace_id, consulta=sanitizar(consulta) if os.getenv('LOG_QUERIES', 'false').lower() == 'true' else '[CONSULTA_OMITIDA]',
                  latencia_ms=round(latencia_ms, 2), estado=estado, estado_tecnico=estado,
                  error=error, herramientas=herramientas or [], modelo=modelo, cache_hit=cache_hit,
                  similitud_cache=similitud_cache, **detalles)
    def limpiar(valor):
        if isinstance(valor, str):
            return sanitizar(valor)
        if isinstance(valor, dict):
            return {k: limpiar(v) for k, v in valor.items()}
        if isinstance(valor, list):
            return [limpiar(v) for v in valor]
        return valor
    evento = limpiar(evento)
    with LOCK:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open('a', encoding='utf-8') as archivo:
            archivo.write(json.dumps(evento, ensure_ascii=False) + '\n')
    return evento
