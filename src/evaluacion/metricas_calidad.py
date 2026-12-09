from collections import Counter, defaultdict


def fraccion(n, d):
    return {'numerador': n, 'denominador': d, 'porcentaje': round(100*n/d, 2) if d else None}


def calcular_calidad(filas):
    independientes = [f for f in filas if not f.get('cache_hit') and f.get('estado_tecnico') == 'success'
                     and f.get('rol', 'prueba') == 'prueba' and f.get('preparacion_ok', True)]
    evaluadas = [f for f in independientes if f.get('calidad') in {'correcta', 'incorrecta', 'parcialmente correcta'}]
    grupos = defaultdict(list)
    for f in independientes:
        if f.get('grupo_consistencia'):
            grupos[f['grupo_consistencia']].append(f)
    pares = iguales = 0
    for grupo in grupos.values():
        for i, a in enumerate(grupo):
            for b in grupo[i+1:]:
                # Solo pares con sesiones distintas y etiqueta semántica revisada.
                if a['session_id'] == b['session_id'] or not a.get('equivalencia') or not b.get('equivalencia'):
                    continue
                pares += 1
                iguales += a['equivalencia'] == b['equivalencia']
    errores = Counter(e for f in filas for e in f.get('tipos_error', []))
    calidades = Counter(f.get('calidad', 'no evaluable') for f in independientes)
    return {'precision': fraccion(sum(f['calidad'] == 'correcta' for f in evaluadas), len(evaluadas)),
            'consistencia': fraccion(iguales, pares),
            'cobertura_revision': fraccion(len(evaluadas), len(independientes)),
            'calidades': {k: calidades[k] for k in ['correcta','incorrecta','parcialmente correcta','no evaluable']},
            'errores': {k: errores[k] for k in ['technical_error','content_error','wrong_tool','missing_tool',
                                              'unsupported_answer','hallucination','cache_error','fallback_error']},
            'total_pruebas': len(filas), 'cache_excluidos': sum(bool(f.get('cache_hit')) for f in filas),
            'fallos_tecnicos': sum(f.get('estado_tecnico') != 'success' for f in filas)}
