import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from tools import (
    consultar_normativa,
    consultar_calendario,
    guardar_recordatorio,
    consultar_recordatorios,
    eliminar_recordatorio,
)


# =========================================================
# CONFIGURACIÓN GENERAL
# =========================================================

load_dotenv()

MODELO = os.getenv(
    "LLM_MODEL",
    "openai/gpt-oss-120b"
)


# =========================================================
# MODELO LLM
# =========================================================

llm = ChatGroq(
    model=MODELO,
    temperature=0.0,
)


# =========================================================
# MEMORIA DE CORTO PLAZO
# =========================================================

memoria_corta = InMemorySaver()


# =========================================================
# HERRAMIENTAS DISPONIBLES
# =========================================================

tools = [
    consultar_normativa,
    consultar_calendario,
    guardar_recordatorio,
    consultar_recordatorios,
    eliminar_recordatorio,
]


# =========================================================
# PROMPT DEL AGENTE
# =========================================================

SYSTEM_PROMPT = """
Eres un Asistente Académico Inteligente de Duoc UC.

Tu principal función es analizar la solicitud del estudiante,
determinar qué herramientas necesita utilizar y ejecutarlas
en el orden adecuado.

HERRAMIENTAS DISPONIBLES:

1. consultar_normativa
   Utilízala para consultas relacionadas con:
   - reglamentos
   - asistencia
   - evaluaciones
   - inasistencias
   - justificaciones
   - procedimientos académicos

2. consultar_calendario
   Utilízala para:
   - fechas académicas
   - inicio o término de clases
   - períodos académicos
   - evaluaciones
   - hitos del calendario

3. guardar_recordatorio
   Utilízala cuando el estudiante solicite guardar
   o recordar información académica.

4. consultar_recordatorios
   Utilízala cuando el estudiante quiera recuperar
   información guardada anteriormente.

5. eliminar_recordatorio
   Utilízala cuando el estudiante solicite borrar
   o eliminar un recordatorio guardado.

REGLAS DE PLANIFICACIÓN:

- Analiza primero toda la solicitud.
- Una consulta puede necesitar más de una herramienta.
- Si existen varios objetivos, utiliza todas las herramientas necesarias.
- Ejecuta las herramientas en un orden lógico.
- Utiliza el resultado de una herramienta antes de decidir
  si necesitas ejecutar otra.
- No inventes información académica.
- Para información institucional debes utilizar las herramientas.
- Mantén el contexto de la conversación.
- Comprende preguntas de seguimiento utilizando mensajes anteriores.
- Si no necesitas una herramienta, puedes responder usando solamente
  el contexto de la conversación.
- Responde siempre en español.

- Antes de ejecutar herramientas, identifica cuántos objetivos
  independientes existen en la solicitud.

- Si una solicitud contiene varios objetivos, DEBES resolver
  cada uno utilizando la herramienta correspondiente antes
  de entregar una respuesta final.

- Una consulta sobre una evaluación pendiente, recuperación,
  ausencia, justificación o procedimiento debe consultar
  consultar_normativa.

- Una consulta sobre cuándo comienzan o terminan las clases
  debe consultar consultar_calendario.

- Ejemplo:
  "Tengo una evaluación pendiente y quiero saber hasta cuándo
  tengo clases"
  requiere consultar_normativa Y consultar_calendario.
"""


# =========================================================
# CREACIÓN DEL AGENTE
# =========================================================

agente = create_agent(
    model=llm,
    tools=tools,
    system_prompt=SYSTEM_PROMPT,
    checkpointer=memoria_corta,
)


# =========================================================
# SESIÓN DE CONVERSACIÓN
# =========================================================

CONFIG = {
    "configurable": {
        "thread_id": "usuario_demo_1"
    }
}


# =========================================================
# FUNCIÓN PARA PROCESAR LA RESPUESTA
# =========================================================

def preguntar_agente(pregunta: str) -> str:
    """
    Envía una pregunta al agente.

    Si el agente utiliza una o más herramientas, devuelve
    directamente los resultados de esas herramientas para
    evitar que el LLM vuelva a reinterpretar información
    académica respaldada por fuentes.

    Si no utiliza herramientas, devuelve la respuesta normal
    del agente utilizando su memoria conversacional.
    """

    resultado = agente.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": pregunta,
                }
            ]
        },
        config=CONFIG,
    )

    mensajes = resultado["messages"]

    # -----------------------------------------------------
    # Localizar el último mensaje enviado por el usuario
    # -----------------------------------------------------

    ultimo_usuario = -1

    for i in range(
        len(mensajes) - 1,
        -1,
        -1
    ):
        if isinstance(
            mensajes[i],
            HumanMessage
        ):
            ultimo_usuario = i
            break

    # Solo analizamos lo ocurrido después
    # de la pregunta actual
    mensajes_actuales = mensajes[
        ultimo_usuario + 1:
    ]

    # -----------------------------------------------------
    # Extraer resultados de Tools usadas en esta interacción
    # -----------------------------------------------------

    resultados_tools = []

    for mensaje in mensajes_actuales:

        if isinstance(
            mensaje,
            ToolMessage
        ):

            nombre_tool = getattr(
                mensaje,
                "name",
                None
            )

            contenido = mensaje.content

            resultados_tools.append(
                {
                    "tool": nombre_tool,
                    "contenido": contenido
                }
            )

    # -----------------------------------------------------
    # Si hubo Tools, devolver sus resultados directamente
    # -----------------------------------------------------

    if resultados_tools:

        # Una sola herramienta
        if len(resultados_tools) == 1:
            return resultados_tools[0][
                "contenido"
            ]

        # Varias herramientas
        respuestas = []

        for resultado_tool in resultados_tools:

            nombre = resultado_tool[
                "tool"
            ]

            contenido = resultado_tool[
                "contenido"
            ]

            if nombre:
                respuestas.append(
                    f"--- {nombre} ---\n\n"
                    f"{contenido}"
                )
            else:
                respuestas.append(
                    contenido
                )

        return "\n\n".join(
            respuestas
        )

    # -----------------------------------------------------
    # Si no hubo Tools, devolver respuesta normal
    # -----------------------------------------------------

    if mensajes_actuales:

        ultimo_mensaje = mensajes_actuales[-1]

        contenido = getattr(
            ultimo_mensaje,
            "content",
            None
        )

        if contenido:
            return contenido

    return (
        "No fue posible generar una respuesta."
    )


# =========================================================
# CHAT EN TERMINAL
# =========================================================

if __name__ == "__main__":

    print(
        "\n=== ASISTENTE ACADÉMICO DUOC UC ==="
    )

    print(
        "Memoria conversacional activada."
    )

    print(
        "Agente con planificación y herramientas."
    )

    print(
        "Escribe 'salir' para finalizar.\n"
    )

    while True:

        pregunta = input(
            "Tú: "
        )

        if pregunta.lower().strip() == "salir":

            print(
                "Asistente: Hasta luego."
            )

            break

        try:

            respuesta = preguntar_agente(
                pregunta
            )

            print(
                f"\nAsistente: {respuesta}\n"
            )

        except Exception as error:

            print(
                f"\nError al ejecutar el agente: "
                f"{error}\n"
            )