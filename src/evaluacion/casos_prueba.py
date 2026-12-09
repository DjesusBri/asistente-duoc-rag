import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / 'data/evaluacion/casos_prueba.json'


def cargar_casos(ruta=DEFAULT):
    casos = json.loads(Path(ruta).read_text(encoding='utf-8'))
    ids = set()
    for c in casos:
        if c['id'] in ids or not c['criterios_esperados'] or not isinstance(c['herramienta_esperada'], list):
            raise ValueError('Caso inválido o duplicado')
        ids.add(c['id'])
        for check in c.get('criterios_automaticos', []):
            re.compile(check['patron'])
        fuente = c.get('fuente_oficial')
        if fuente:
            contenido = (ROOT / fuente['archivo']).read_bytes()
            if hashlib.sha256(contenido).hexdigest() != fuente['sha256']:
                raise ValueError(f"La fuente de {c['id']} cambió: revisar criterios antes de medir")
    return casos
