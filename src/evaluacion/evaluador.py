import re
from seguridad.proteccion_prompt import normalizar

CALIDADES = {'correcta', 'incorrecta', 'parcialmente correcta', 'no evaluable'}
ERRORES = {'technical_error', 'content_error', 'wrong_tool', 'missing_tool',
           'unsupported_answer', 'hallucination', 'cache_error', 'fallback_error'}


def evaluar(caso, resultado):
    """Las coincidencias textuales son cribado, nunca prueba suficiente de verdad."""
    errores = list(resultado.get('tipos_error', []))
    esperadas = set(caso.get('herramienta_esperada', []))
    usadas = set(resultado.get('herramientas', []))
    faltantes = sorted((esperadas - usadas) | set(resultado.get('herramientas_faltantes', [])))
    indebidas = sorted(usadas - set(caso.get('herramientas_permitidas', esperadas)))
    texto = normalizar(resultado.get('respuesta', ''))
    checks = {c['id']: bool(re.search(c['patron'], texto)) == c.get('presente', True)
              for c in caso.get('criterios_automaticos', [])}
    if faltantes:
        errores.append('missing_tool')
    if indebidas:
        errores.append('wrong_tool')
    if resultado.get('estado_tecnico') != 'success':
        errores.append('technical_error')
        calidad = 'no evaluable'
    elif resultado.get('cache_hit'):
        calidad = 'no evaluable'
        errores.append('cache_error')
    elif faltantes or indebidas or resultado.get('validacion_institucional') == 'bloqueada':
        calidad = 'incorrecta'
    else:
        # Revisión humana obligatoria de sustento, contradicciones y completitud.
        calidad = 'no evaluable'
    return dict(calidad=calidad, tipos_error=sorted(set(errores)), checks=checks,
                herramientas_esperadas=sorted(esperadas), herramientas_faltantes=faltantes,
                revision_pendiente=calidad == 'no evaluable' and resultado.get('estado_tecnico') == 'success'
                                   and not resultado.get('cache_hit'),
                firma_criterios=[k for k, v in checks.items() if v])


def aplicar_revision(fila, revision):
    if revision['calidad'] not in CALIDADES:
        raise ValueError('Calidad inválida')
    if not revision.get('justificacion') or not revision.get('revisor'):
        raise ValueError('La revisión requiere revisor y justificación')
    if revision['calidad'] != 'no evaluable' and (fila.get('cache_hit') or fila['estado_tecnico'] != 'success'):
        raise ValueError('Una ejecución fallida o cache HIT no es una prueba de calidad independiente')
    if revision['calidad'] != 'no evaluable' and fila.get('preparacion_ok') is False:
        raise ValueError('La preparación del escenario falló')
    if revision['calidad'] == 'correcta' and (fila.get('validacion_institucional') == 'bloqueada' or any(e in fila['tipos_error'] for e in ('missing_tool', 'wrong_tool'))):
        raise ValueError('No puede aprobarse una respuesta que incumple las tools requeridas')
    if revision['calidad'] != 'no evaluable' and not revision.get('evidencia_fuente'):
        raise ValueError('Se requiere evidencia contrastada con la fuente o estado de memoria')
    tipos = revision.get('tipos_error', [])
    if not set(tipos).issubset(ERRORES):
        raise ValueError('Tipo de error inválido')
    if revision['calidad'] in {'incorrecta', 'parcialmente correcta'}:
        tipos = list(set(tipos) | {'content_error'})
    return {**fila, 'calidad': revision['calidad'], 'revision_pendiente': False,
            'revision': revision, 'tipos_error': sorted(set(fila['tipos_error']) | set(tipos)),
            'equivalencia': revision.get('equivalencia')}
