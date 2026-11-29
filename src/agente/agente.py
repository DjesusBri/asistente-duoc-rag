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
# FUNCIÓN PARA PROCESAR LA RESPUESTA
# =========================================================

def preguntar_agente(
    pregunta: str,
    thread_id: str = "usuario_demo_1"
):
    """
    Envía una pregunta al agente.

    Retorna:
        respuesta: texto que será mostrado al usuario.
        herramientas_usadas: lista con las Tools ejecutadas
        durante esta interacción.

    El thread_id permite asociar la memoria conversacional
    a una sesión específica.
    """

    # -----------------------------------------------------
    # CONFIGURACIÓN DE MEMORIA PARA ESTA SESIÓN
    # -----------------------------------------------------

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }


    # -----------------------------------------------------
    # EJECUTAR AGENTE
    # -----------------------------------------------------

    resultado = agente.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": pregunta,
                }
            ]
        },
        config=config,
    )

    mensajes = resultado["messages"]


    # -----------------------------------------------------
    # LOCALIZAR ÚLTIMO MENSAJE DEL USUARIO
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


    # -----------------------------------------------------
    # ANALIZAR SOLO LA INTERACCIÓN ACTUAL
    # -----------------------------------------------------

    mensajes_actuales = mensajes[
        ultimo_usuario + 1:
    ]


    # -----------------------------------------------------
    # EXTRAER RESULTADOS Y NOMBRES DE TOOLS
    # -----------------------------------------------------

    resultados_tools = []
    herramientas_usadas = []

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


            # Guardar nombre de la herramienta
            if (
                nombre_tool
                and nombre_tool not in herramientas_usadas
            ):
                herramientas_usadas.append(
                    nombre_tool
                )


            resultados_tools.append(
                {
                    "tool": nombre_tool,
                    "contenido": contenido
                }
            )


    # -----------------------------------------------------
    # SI HUBO UNA TOOL
    # -----------------------------------------------------

    if len(resultados_tools) == 1:

        respuesta = resultados_tools[0][
            "contenido"
        ]

        return (
            respuesta,
            herramientas_usadas
        )


    # -----------------------------------------------------
    # SI HUBO VARIAS TOOLS
    # -----------------------------------------------------

    if len(resultados_tools) > 1:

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


        respuesta = "\n\n".join(
            respuestas
        )

        return (
            respuesta,
            herramientas_usadas
        )


    # -----------------------------------------------------
    # SI NO HUBO TOOLS
    # -----------------------------------------------------

    if mensajes_actuales:

        ultimo_mensaje = mensajes_actuales[-1]

        contenido = getattr(
            ultimo_mensaje,
            "content",
            None
        )

        if contenido:

            return (
                contenido,
                herramientas_usadas
            )


    return (
        "No fue posible generar una respuesta.",
        herramientas_usadas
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


    # Sesión propia para uso desde terminal
    thread_terminal = "terminal_demo_1"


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

            respuesta, herramientas = preguntar_agente(
                pregunta,
                thread_id=thread_terminal
            )

            print(
                f"\nAsistente: {respuesta}"
            )

            if herramientas:

                print(
                    "\nHerramientas usadas: "
                    + ", ".join(herramientas)
                )

            print()


        except Exception as error:

            print(
                f"\nError al ejecutar el agente: "
                f"{error}\n"
            )