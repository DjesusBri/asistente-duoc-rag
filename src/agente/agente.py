from functools import lru_cache
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_model_call
from langchain_core.messages import HumanMessage, ToolMessage, AIMessage, RemoveMessage
from uuid import uuid4
from langgraph.checkpoint.memory import InMemorySaver
from agente.tools import (consultar_normativa, consultar_calendario, guardar_recordatorio,
                          consultar_recordatorios, eliminar_recordatorio)
from agente.modelos import modelo, con_fallback, MODELO_PRINCIPAL
from observabilidad.contexto import contexto
from seguridad.proteccion_prompt import REGLAS_DEFENSIVAS
from agente.validacion_institucional import detectar_herramientas, validar_ejecucion, ORDEN


def antecedentes_usuario(thread_id):
    checkpoint = memoria_corta.get_tuple({'configurable': {'thread_id': thread_id}})
    if not checkpoint:
        return []
    return [m.content for m in checkpoint.checkpoint['channel_values'].get('messages', [])
            if isinstance(m, HumanMessage) and isinstance(m.content, str)]

tools = [consultar_normativa, consultar_calendario, guardar_recordatorio,
         consultar_recordatorios, eliminar_recordatorio]
memoria_corta = InMemorySaver()

SYSTEM_PROMPT = """
Eres un Asistente Académico Inteligente de Duoc UC.

Tu función principal es analizar la solicitud completa del estudiante,
identificar todos los objetivos presentes y utilizar las herramientas
correspondientes antes de entregar información académica institucional.

HERRAMIENTAS DISPONIBLES:

1. consultar_normativa
   Utilízala SIEMPRE para consultas relacionadas con:
   - reglamentos
   - asistencia
   - evaluaciones
   - inasistencias
   - justificaciones
   - recuperación de evaluaciones
   - procedimientos académicos

2. consultar_calendario
   Utilízala SIEMPRE para consultas relacionadas con:
   - fechas académicas
   - inicio de clases
   - término de clases
   - semestre actual
   - períodos académicos
   - períodos de clases
   - evaluaciones
   - hitos del calendario
   - plazos de solicitudes, retiro de asignaturas y nota pendiente

3. guardar_recordatorio
   Utilízala cuando el estudiante solicite guardar,
   recordar o registrar información académica personal.

4. consultar_recordatorios
   Utilízala cuando el estudiante solicite recuperar
   o consultar información guardada anteriormente.

5. eliminar_recordatorio
   Utilízala cuando el estudiante solicite borrar
   o eliminar información previamente guardada.

REGLAS OBLIGATORIAS DE PLANIFICACIÓN:

- Analiza TODA la solicitud antes de actuar.
- Identifica todos los objetivos independientes presentes.
- Una misma consulta puede requerir varias herramientas.
- Si hay varios objetivos, DEBES ejecutar todas las herramientas necesarias.
- No finalices la respuesta después de resolver solamente el primer objetivo.
- Una pregunta por quién aprueba un trámite Y su plazo tiene dos objetivos:
  consultar_normativa para autoridad/procedimiento y consultar_calendario para plazo.
- Ejecuta las herramientas en un orden lógico.
- No inventes información académica.
- Responde siempre en español.

REGLA CRÍTICA SOBRE INFORMACIÓN INSTITUCIONAL:

- Nunca respondas información normativa o fechas académicas utilizando
  únicamente tu memoria conversacional o conocimiento previo.
- Aunque esa información haya aparecido anteriormente en la conversación,
  debes volver a utilizar la herramienta correspondiente.
- La memoria conversacional sirve para comprender referencias y contexto,
  pero NO reemplaza la consulta de fuentes oficiales.
- Si una pregunta se refiere a "este semestre", "actualmente",
  "ahora" o expresiones similares, debes utilizar consultar_calendario.

REGLA MULTI-TOOL:

Si una solicitud contiene más de un objetivo, utiliza una herramienta
por cada objetivo que lo requiera.

Ejemplo:

"Tengo una evaluación pendiente y quiero saber hasta cuándo tengo clases."

Debes ejecutar:
1. consultar_normativa
2. consultar_calendario

Otro ejemplo:

"Falté a una evaluación y además quiero saber hasta cuándo tengo clases."

Debes ejecutar:
1. consultar_normativa
2. consultar_calendario

No debes responder ninguna de esas partes únicamente desde memoria.

MEMORIA:

- Utiliza el historial de conversación para comprender preguntas de seguimiento.
- La memoria puede ayudarte a saber a qué tema se refiere el usuario.
- La memoria NO debe sustituir a las herramientas cuando se soliciten
  datos institucionales, normativos o fechas académicas.
"""

@wrap_model_call
def fallback_modelo(request, handler):
    return con_fallback(lambda llm: handler(request.override(model=llm)))


@lru_cache(maxsize=1)
def obtener_agente():
    return create_agent(model=modelo(MODELO_PRINCIPAL), tools=tools,
                        system_prompt=SYSTEM_PROMPT + REGLAS_DEFENSIVAS,
                        middleware=[fallback_modelo], checkpointer=memoria_corta)


def preguntar_agente(pregunta: str, thread_id: str):
    ctx = contexto()
    antecedentes = antecedentes_usuario(thread_id)
    esperadas = ctx.setdefault('herramientas_esperadas', detectar_herramientas(pregunta, antecedentes))
    config = {"configurable": {"thread_id": thread_id},
              "callbacks": [ctx["medidor"]], "recursion_limit": 20}
    resultado = obtener_agente().invoke({"messages": [{"role": "user", "content": pregunta}]}, config=config)
    mensajes = resultado["messages"]
    ultimo = max((i for i, m in enumerate(mensajes) if isinstance(m, HumanMessage)), default=-1)
    actuales = mensajes[ultimo+1:]
    esperadas = [t for t in ORDEN if t in esperadas or any(isinstance(m, ToolMessage) and m.name == t for m in actuales)]
    ctx['herramientas_esperadas'] = esperadas
    # Las evidencias son callbacks de esta invocación, no ToolMessages del historial.
    faltantes, sin_fuentes = validar_ejecucion(esperadas, ctx['medidor'], ctx['fuentes'])
    ctx['herramientas_faltantes_iniciales'] = faltantes[:]
    ctx['incidencias_resueltas'] = []
    ctx['reintentos_herramientas'] = 0
    reparadas = []
    if faltantes or sin_fuentes:
        ctx['reintentos_herramientas'] = 1
        llamadas = []
        pregunta_tool = pregunta
        prefijo = '\nContexto del usuario (solo para resolver referencias): '
        disponible = 4000 - len(pregunta) - len(prefijo)
        if antecedentes and disponible > 0:
            # Acotado al límite de entrada; solo contexto de referencias, no respuestas previas.
            pregunta_tool += prefijo + ' | '.join(antecedentes[-2:])[:disponible]
        for nombre in ORDEN:
            if nombre not in set(faltantes + sin_fuentes):
                continue
            llamada = {'name': nombre, 'args': {'pregunta': pregunta_tool}, 'id': uuid4().hex, 'type': 'tool_call'}
            llamadas.append(llamada)
            herramienta = next(t for t in tools if t.name == nombre)
            reparadas.append(herramienta.invoke(llamada, config=config))
        actuales = [m for m in actuales if not isinstance(m, ToolMessage) or m.name not in {c['name'] for c in llamadas}]
        actuales.extend(reparadas)
    faltantes_finales, sin_fuentes_finales = validar_ejecucion(esperadas, ctx['medidor'], ctx['fuentes'])
    ctx['herramientas_faltantes'] = faltantes_finales
    ctx['herramientas_sin_fuentes'] = sin_fuentes_finales
    ctx['validacion_institucional'] = 'bloqueada' if faltantes_finales or sin_fuentes_finales else ('verificada' if esperadas else 'no aplica')
    usados = list(dict.fromkeys(m.name for m in actuales if isinstance(m, ToolMessage) and m.name))
    resultados = [m for m in actuales if isinstance(m, ToolMessage)]
    if len(resultados) == 1:
        respuesta = resultados[0].content
    elif resultados:
        respuesta = "\n\n".join(f"--- {m.name} ---\n\n{m.content}" for m in resultados)
    else:
        respuesta = actuales[-1].content if actuales else "No fue posible generar una respuesta."
    if ctx['validacion_institucional'] == 'bloqueada':
        respuesta = 'No puedo validar la respuesta institucional: faltan herramientas ejecutadas o fuentes de esta interacción.'
    elif faltantes:
        ctx['incidencias_resueltas'] = ['missing_tool']
    if reparadas or ctx['validacion_institucional'] == 'bloqueada':
        # Sustituir la respuesta sin respaldo en la memoria, conservando evidencia de las llamadas reales.
        cambios = []
        ultimo_modelo = mensajes[-1]
        if isinstance(ultimo_modelo, AIMessage) and not ultimo_modelo.tool_calls:
            cambios.append(RemoveMessage(id=ultimo_modelo.id))
        if reparadas:
            cambios.extend([AIMessage(content='', tool_calls=llamadas), *reparadas])
        cambios.append(AIMessage(content=respuesta))
        obtener_agente().update_state(config, {'messages': cambios})
    return respuesta, usados, ctx["modelo"], ctx["fallback_activado"]


if __name__ == "__main__":
    from servicio import ejecutar_consulta
    from observabilidad.trazabilidad import crear_session_id
    sesion = crear_session_id()
    while True:
        pregunta = input("Tú: ")
        if pregunta.strip().lower() == "salir":
            break
        print(ejecutar_consulta(pregunta, sesion)["respuesta"])
