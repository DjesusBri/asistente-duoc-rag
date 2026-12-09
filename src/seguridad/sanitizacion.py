import os
import re

PATRONES = {
    "EMAIL": r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b",
    "RUT": r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b",
    "TOKEN": r"\b(?:gsk_|sk-|ghp_|github_pat_)[A-Za-z0-9_-]+|\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",
    "PHONE": r"(?<!\w)(?:\+?56[ -]?)?9(?:[ -]?\d){8}(?!\d)",
    "SECRET": r"(?i)\b(?:password|contraseña|clave|api[_ -]?key|token)\s*[:=]\s*[^\s,;]+",
}


def sanitizar(texto):
    texto = str(texto)
    for nombre, patron in PATRONES.items():
        texto = re.sub(patron, f"[{nombre}_REDACTED]", texto)
    for nombre, valor in os.environ.items():
        if any(x in nombre.upper() for x in ("KEY", "SECRET", "TOKEN", "PASSWORD")) and len(valor) >= 8:
            texto = texto.replace(valor, "[SECRET_REDACTED]")
    return texto


def contiene_sensible(texto):
    return sanitizar(texto) != texto


def validar_salida(texto):
    if not isinstance(texto, str) or not texto.strip():
        raise ValueError("Respuesta vacía o formato no soportado")
    return sanitizar(texto)
