"""Estado por consulta propagado a los workers de LangGraph mediante ContextVar."""
from contextvars import ContextVar

consulta_actual = ContextVar("consulta_actual", default=None)


def contexto():
    valor = consulta_actual.get()
    if valor is None:
        raise RuntimeError("Se requiere una sesión de ejecución")
    return valor
