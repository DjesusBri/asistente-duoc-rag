"""Único flujo de ejecución compartido por Streamlit, terminal y evaluación."""
import os
import time
from datetime import datetime, timezone
from dotenv import load_dotenv
from observabilidad.contexto import consulta_actual
from observabilidad.instrumentacion import Medidor
from observabilidad.trazabilidad import crear_trace_id
from observabilidad.logger import registrar_evento
from observabilidad.cache_semantica import buscar_en_cache, guardar_en_cache, desactivada
from seguridad.validacion_entrada import validar_entrada
from seguridad.sanitizacion import validar_salida
from agente.validacion_institucional import detectar_herramientas, validar_ejecucion

load_dotenv()


def memoria_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / 1024**2, 2)
    except (ImportError, OSError):
        return None


def ejecutar_consulta(pregunta, session_id, *, disable_cache=False, force_fallback=None,
                      sin_historial=False, memory_dir=None, registrar=True):
    inicio = time.perf_counter()
    medidor = Medidor()
    ctx = dict(session_id=session_id, medidor=medidor, fuentes=[], memory_dir=memory_dir,
               pregunta=pregunta,
               modelo=None, fallback_activado=False, fallback_motivos=[], reintentos=0,
               force_fallback=(os.getenv('FORCE_MODEL_FALLBACK', 'false').lower() == 'true'
                               if force_fallback is None else force_fallback))
    token = consulta_actual.set(ctx)
    resultado = dict(trace_id=crear_trace_id(), session_id=session_id,
                     inicio_total=datetime.now(timezone.utc).isoformat(), memory_mb_before=memoria_mb(),
                     herramientas=[], cache_hit=False, similitud_cache=None, cache_scope='session',
                     estado='success', calidad='no evaluable', tipos_error=[], error=None,
                     tiempo_cache_ms=0.0, tiempo_agente_ms=0.0, cache_guardada=False)
    cache_off = disable_cache or desactivada() or ctx['force_fallback']
    resultado['cache_status'] = 'disabled' if cache_off else 'miss'
    try:
        pregunta = validar_entrada(pregunta)
        from agente.agente import antecedentes_usuario
        ctx['herramientas_esperadas'] = detectar_herramientas(pregunta, antecedentes_usuario(session_id))
        respuesta = None
        if not cache_off:
            t = time.perf_counter()
            try:
                respuesta, similitud, _ = buscar_en_cache(pregunta, session_id)
                resultado.update(cache_hit=respuesta is not None, similitud_cache=similitud)
                if respuesta is not None:
                    # Un HIT no acredita ejecución institucional en esta interacción.
                    # Esta caché solo admite contenido institucional. Ante intención
                    # no reconocida, verificar ambas fuentes en vez de eludir el control.
                    ctx['herramientas_esperadas'] = ctx['herramientas_esperadas'] or ['consultar_normativa', 'consultar_calendario']
                    resultado.update(cache_hit=False, cache_candidate_hit=True, cache_status='revalidation_required')
                    respuesta = None
            except Exception:
                resultado['tipos_error'].append('cache_error')
            finally:
                resultado['tiempo_cache_ms'] += (time.perf_counter()-t)*1000
        if respuesta is None:
            from agente.agente import preguntar_agente
            t = time.perf_counter()
            try:
                respuesta, usadas, _, _ = preguntar_agente(pregunta, thread_id=session_id)
                resultado['herramientas'] = usadas
            finally:
                resultado['tiempo_agente_ms'] = (time.perf_counter()-t)*1000
        else:
            resultado['cache_status'] = 'hit'
            from agente.agente import obtener_agente
            from langchain_core.messages import HumanMessage, AIMessage
            obtener_agente().update_state({'configurable': {'thread_id': session_id}},
                {'messages': [HumanMessage(content=pregunta), AIMessage(content=respuesta)]})
        from agente.agente import SYSTEM_PROMPT
        if any(line.strip() in respuesta for line in SYSTEM_PROMPT.splitlines() if len(line.strip()) > 65):
            raise ValueError('La salida reproduce instrucciones internas')
        respuesta = validar_salida(respuesta)
        resultado['respuesta'] = respuesta
        if not cache_off and not resultado['cache_hit'] and ctx.get('validacion_institucional') != 'bloqueada' and not any(c['error'] for c in medidor.tool_calls):
            t = time.perf_counter()
            try:
                resultado['cache_guardada'] = guardar_en_cache(pregunta, respuesta, resultado['herramientas'],
                    session_id=session_id, fuentes=ctx['fuentes'], sin_historial=sin_historial)
            except Exception:
                resultado['tipos_error'].append('cache_error')
            finally:
                resultado['tiempo_cache_ms'] += (time.perf_counter()-t)*1000
    except ValueError as exc:
        resultado.update(estado='error', error=type(exc).__name__, respuesta='La consulta o respuesta no superó la validación.')
        resultado['tipos_error'].append('technical_error')
    except Exception as exc:
        resultado.update(estado='error', error=type(exc).__name__,
                         respuesta='No fue posible completar la consulta. Revisa el trace_id en observabilidad.')
        resultado['tipos_error'].append('fallback_error' if ctx.get('fallback_error') else 'technical_error')
    finally:
        esperadas = ctx.get('herramientas_esperadas', [])
        faltantes, sin_fuentes = validar_ejecucion(esperadas, medidor, ctx['fuentes'])
        resultado.update(herramientas_esperadas=esperadas, herramientas_faltantes=faltantes,
                         herramientas_sin_fuentes=sin_fuentes,
                         herramientas_faltantes_iniciales=ctx.get('herramientas_faltantes_iniciales', []),
                         incidencias_resueltas=ctx.get('incidencias_resueltas', []),
                         reintentos_herramientas=ctx.get('reintentos_herramientas', 0),
                         validacion_institucional=ctx.get('validacion_institucional', 'no aplica'))
        if faltantes or sin_fuentes:
            resultado.update(calidad='incorrecta', validacion_institucional='bloqueada',
                             respuesta='No puedo validar la respuesta institucional: faltan herramientas ejecutadas o fuentes de esta interacción.')
            if faltantes:
                resultado['tipos_error'].append('missing_tool')
            if sin_fuentes:
                resultado['tipos_error'].append('unsupported_answer')
        resultado.update(medidor.resumen())
        resultado.update(modelo='cache' if resultado['cache_hit'] else ctx['modelo'],
                         modelo_principal=os.getenv('LLM_MODEL', 'openai/gpt-oss-120b'),
                         fallback_activado=ctx['fallback_activado'], fallback_motivo=list(dict.fromkeys(ctx['fallback_motivos'])),
                         reintentos=ctx['reintentos'], fuentes=ctx['fuentes'],
                         tiempo_reintentos_ms=ctx.get('tiempo_reintentos_ms', 0),
                         memory_mb_after=memoria_mb(), fin_total=datetime.now(timezone.utc).isoformat())
        # También conservar tools intentadas si el agente falla antes de retornar.
        resultado['herramientas'] = list(dict.fromkeys(resultado['herramientas'] + [c['tool'] for c in medidor.tool_calls]))
        if any(c['error'] for c in medidor.tool_calls):
            resultado['estado'] = 'error'
            resultado['error'] = resultado['error'] or next(c['error'] for c in medidor.tool_calls if c['error'])
            resultado['tipos_error'] = list(set(resultado['tipos_error']) | {'technical_error'})
        resultado['latencia_ms'] = round((time.perf_counter()-inicio)*1000, 2)
        resultado['latencia_total_ms'] = resultado['latencia_ms']
        resultado['estado_tecnico'] = resultado['estado']
        consulta_actual.reset(token)
    if registrar:
        registrar_resultado(pregunta, resultado)
    return resultado


def registrar_resultado(pregunta, resultado):
    datos = {k: v for k, v in resultado.items() if k not in {'respuesta', 'estado_tecnico', 'pregunta', 'recordatorios_finales', 'revision'}}
    registrar_evento(consulta=pregunta, **datos)
