"""Caché conservadora por sesión y solo para consultas públicas autocontenidas."""
import hashlib
import json
import os
import re
import time
from pathlib import Path
from threading import RLock
import numpy as np
from seguridad.sanitizacion import contiene_sensible
from seguridad.proteccion_prompt import normalizar, detectar_inyeccion

BASE_DIR = Path(__file__).resolve().parents[2]
CACHE_FILE = BASE_DIR / 'data' / 'cache' / 'cache_segura_v2.json'
UMBRAL_SIMILITUD = 0.98
LOCK = RLock()
PERMITIDAS = {'consultar_normativa', 'consultar_calendario'}


def desactivada():
    return os.getenv('EVALUATION_DISABLE_CACHE', 'false').lower() == 'true'


def es_consulta_cacheable(pregunta):
    texto = normalizar(pregunta)
    return (not contiene_sensible(pregunta) and not detectar_inyeccion(pregunta)
            and not re.search(r'\b(mi|mis|me|yo|soy|llamo|recuerda|recordatorio\w*|guarda\w*|elimina\w*|borra\w*|anterior|eso|ahora|actual|este|esta|clave|token|rut|telefono|correo)\b', texto)
            and bool(re.search(r'\b(reglamento|asistencia|calendario|clases|academico|academica|evaluaciones)\b', texto))
            and len(texto.split()) >= 5)


def version_fuentes():
    digest = hashlib.sha256()
    for ruta in sorted((BASE_DIR / 'data' / 'pdf').glob('*.pdf')) + sorted((BASE_DIR / 'vectorstore_duoc').glob('*')):
        if ruta.is_file():
            stat = ruta.stat()
            digest.update(f'{ruta.name}:{stat.st_size}:{stat.st_mtime_ns}'.encode())
    return digest.hexdigest()


def cargar_cache():
    try:
        datos = json.loads(CACHE_FILE.read_text(encoding='utf-8'))
        return datos if isinstance(datos, list) else []
    except (OSError, ValueError):
        return []


def similitud_coseno(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if a.shape != b.shape or not a.size:
        return 0.0
    denominador = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / denominador) if denominador else 0.0


def embedding(pregunta):
    from agente.tools import cargar_vectorstore
    return cargar_vectorstore().embedding_function.embed_query(pregunta)


def buscar_en_cache(pregunta, session_id=None):
    if desactivada() or not session_id or not es_consulta_cacheable(pregunta):
        return None, 0.0, None
    version = version_fuentes()
    registros = [r for r in cargar_cache() if r.get('session_id') == session_id
                 and r.get('version_fuentes') == version
                 and r.get('expires_at', 0) > time.time() and r.get('policy_version') == 2]
    if not registros:
        return None, 0.0, None
    vector = embedding(pregunta)
    for r in registros:
        similitud = similitud_coseno(vector, r['embedding'])
        # La similitud no prueba equivalencia: no intercambiar años, negaciones o hitos.
        if normalizar(pregunta).strip() == normalizar(r['pregunta']).strip() and similitud >= UMBRAL_SIMILITUD:
            return r['respuesta'], similitud, r['pregunta']
    return None, 0.0, None


def guardar_en_cache(pregunta, respuesta, herramientas=None, *, session_id=None, fuentes=None, sin_historial=False):
    if (desactivada() or not session_id or not sin_historial or not es_consulta_cacheable(pregunta)
            or contiene_sensible(respuesta) or not fuentes or not herramientas
            or not set(herramientas).issubset(PERMITIDAS)):
        return False
    texto = normalizar(respuesta)
    if re.search(r'no (?:hay|existe|encontre|se encontro|se encuentra|se indica|se dispone|dispongo)|insuficiente|precisa|aclarar|no puedo', texto):
        return False
    if not any(normalizar(Path(f['source']).name).split('.')[0] in texto for f in fuentes if f.get('source')):
        return False
    registro = dict(pregunta=pregunta, respuesta=respuesta, herramientas=herramientas,
                    session_id=session_id, cache_scope='session', fuentes=fuentes,
                    policy_version=2, version_fuentes=version_fuentes(), expires_at=time.time()+3600,
                    embedding=embedding(pregunta))
    with LOCK:
        datos = [r for r in cargar_cache() if r.get('expires_at', 0) > time.time()]
        datos = [r for r in datos if (r.get('session_id'), r.get('pregunta')) != (session_id, pregunta)]
        datos.append(registro)
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        temporal = CACHE_FILE.with_suffix('.tmp')
        temporal.write_text(json.dumps(datos[-200:], ensure_ascii=False), encoding='utf-8')
        os.replace(temporal, CACHE_FILE)
    return True
