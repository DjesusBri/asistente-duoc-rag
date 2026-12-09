"""Complementa FAISS con artículos completos del reglamento local.

Los chunks cortos pueden cortar el sujeto o la condición de una norma. Esta búsqueda
léxica auxiliar conserva artículos y páginas; no sustituye FAISS ni decide la respuesta.
"""
import math
import re
from functools import lru_cache
from pathlib import Path
from pypdf import PdfReader
from langchain_core.documents import Document
from seguridad.proteccion_prompt import normalizar

PDF_DIR = Path(__file__).resolve().parents[2] / 'data/pdf'
STOP = set('a al algo alguna algun ante bajo cada como con cual cuales cuando de del debe deben desde donde el ella en es esta este esto hasta la las lo los mas me mi no o para por que quien se si sin sobre su sus un una uno y'.split())


def terminos(texto):
    texto = normalizar(texto).replace('reprueb', 'reprob').replace('aprueb', 'aprob')
    return {t.rstrip('s')[:5] for t in re.findall(r'[a-z]+', texto) if len(t) > 2 and t not in STOP}


@lru_cache(maxsize=4)
def articulos(ruta, version):
    paginas = [p.extract_text() or '' for p in PdfReader(ruta).pages]
    completo = '\n'.join(paginas)
    inicios = list(re.finditer(r'Artículo\s+N[°º]\s*\d+\s*\.', completo))
    offsets, offset = [], 0
    for pagina in paginas:
        offsets.append(offset)
        offset += len(pagina)+1
    docs = []
    for i, match in enumerate(inicios):
        fin = inicios[i+1].start() if i+1 < len(inicios) else len(completo)
        contenido = completo[match.start():fin].strip()
        pagina = max(j for j, pos in enumerate(offsets) if pos <= match.start())
        docs.append(Document(page_content=contenido, metadata={'source': Path(ruta).name,
                    'page': pagina, 'tipo_fuente': 'PDF artículo completo'}))
    return docs


def buscar_articulos(pregunta, limite=4):
    docs = []
    for ruta in sorted(PDF_DIR.glob('NUEVO*REGLAMENTO*.pdf')):
        docs.extend(articulos(str(ruta), ruta.stat().st_mtime_ns))
    query = terminos(pregunta)
    conjuntos = [terminos(d.page_content) for d in docs]
    pesos = {t: math.log(1 + len(docs)/(1 + sum(t in ts for ts in conjuntos))) for t in query}
    ranked = []
    for doc, ts in zip(docs, conjuntos):
        comunes = query & ts
        if comunes:
            score = sum(pesos[t] for t in comunes) / (1 + len(ts)/400)
            ranked.append((score, doc))
    return [d for _, d in sorted(ranked, key=lambda par: par[0], reverse=True)[:limite]]
