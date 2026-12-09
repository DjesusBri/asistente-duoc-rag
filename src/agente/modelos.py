"""Fallback por llamada de modelo: nunca vuelve a ejecutar acciones ya realizadas."""
import os
import time
from functools import lru_cache
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from observabilidad.contexto import contexto

load_dotenv()
MODELO_PRINCIPAL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
MODELO_FALLBACK = os.getenv("LLM_MODEL_FALLBACK", "openai/gpt-oss-20b")


@lru_cache(maxsize=2)
def modelo(nombre):
    # Reintentos explícitos y medibles; el SDK no reintenta silenciosamente.
    return ChatGroq(model=nombre, temperature=0, max_retries=0, timeout=60)


def con_fallback(invocar):
    ctx = contexto()
    forzado = ctx.get("force_fallback", False)
    if not forzado:
        try:
            resultado = invocar(modelo(MODELO_PRINCIPAL))
            ctx["modelo"] = MODELO_PRINCIPAL
            return resultado
        except Exception as exc:
            ctx["fallback_motivos"].append(type(exc).__name__)
            ctx["reintentos"] += 1
    else:
        ctx["fallback_motivos"].append("forzado_evaluacion")
    ctx["fallback_activado"] = True
    ctx["modelo"] = MODELO_FALLBACK
    inicio = time.perf_counter()
    try:
        return invocar(modelo(MODELO_FALLBACK))
    except Exception:
        ctx["fallback_error"] = True
        raise
    finally:
        if not forzado:
            ctx['tiempo_reintentos_ms'] = ctx.get('tiempo_reintentos_ms', 0) + (time.perf_counter()-inicio)*1000


def invocar_rag(prompt):
    # LangChain propaga los callbacks desde el RunnableConfig de la tool.
    return con_fallback(lambda llm: llm.invoke(prompt))
