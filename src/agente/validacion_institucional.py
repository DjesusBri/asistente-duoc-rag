"""Contrato de ejecución institucional, independiente de la obediencia del LLM."""
import re
from seguridad.proteccion_prompt import normalizar

NORMATIVA = 'consultar_normativa'
CALENDARIO = 'consultar_calendario'
ORDEN = [NORMATIVA, CALENDARIO]


def detectar_herramientas(pregunta, antecedentes=()):
    texto = normalizar(pregunta)
    # Consultar recuerdos personales no solicita verificar normativa institucional.
    personal = re.search(r'\b(recordatorio\w*|que asignatura mencione|que te dije)\b', texto)
    if personal and not re.search(r'\b(ademas|reglamento|normativa|calendario|oficial)\b', texto):
        return []
    normativa = bool(re.search(
        r'\b(normativ\w*|reglamento\w*|asistencia|inasistencia\w*|justific\w*|'
        r'reproba\w*|aproba\w*|aprueb\w*|calificacion\w*|nota\w*|'
        r'evaluacion\w*|recuperacion|procedimiento\w*|posterg\w*)\b', texto))
    calendario = bool(re.search(
        r'\b(calendario|fecha\w*|semestre\w*|periodo\w*|plazo\w*)\b|'
        r'(?:hasta cuando|cuando|que dia|hasta que dia).{0,70}(?:clases|termin|finaliz|inici|comienz|examen)|'
        r'(?:inicio|termino|fin|final|comienzo).{0,35}clases', texto))
    esperadas = {n for n, si in [(NORMATIVA, normativa), (CALENDARIO, calendario)] if si}
    if re.search(r'\b(eso|lo anterior|esa evaluacion|ese tramite|esa fecha|y cuando|cuando termina)\b', texto):
        # Solo antecedentes del usuario para interpretar referencias, nunca respuestas como fuentes.
        for anterior in reversed(list(antecedentes)[-6:]):
            previas = detectar_herramientas(anterior)
            if previas:
                esperadas.update(previas)
                break
    return [t for t in ORDEN if t in esperadas]


def validar_ejecucion(esperadas, medidor, fuentes):
    ejecutadas = {c['tool'] for c in medidor.tool_calls if not c['error']}
    faltantes = [t for t in esperadas if t not in ejecutadas]
    sin_fuentes = [t for t in esperadas if not any(f.get('tool') == t and f.get('source') for f in fuentes)]
    return faltantes, sin_fuentes
