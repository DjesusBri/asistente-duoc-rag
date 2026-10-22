import sys
from pathlib import Path

import streamlit as st


# =========================================================
# CONFIGURAR IMPORTS DEL PROYECTO
# =========================================================

BASE_DIR = Path(__file__).resolve().parent
AGENTE_DIR = BASE_DIR / "src" / "agente"

if str(AGENTE_DIR) not in sys.path:
    sys.path.append(str(AGENTE_DIR))

from agente import preguntar_agente


# =========================================================
# CONFIGURACIÓN DE PÁGINA
# =========================================================

st.set_page_config(
    page_title="Asistente Académico Duoc UC",
    page_icon="🎓",
    layout="centered"
)


# =========================================================
# ESTILOS
# =========================================================

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    [data-testid="stSidebar"] {
        min-width: 280px;
        max-width: 280px;
    }

    .estado-agente {
        padding: 10px 12px;
        border-radius: 10px;
        background-color: rgba(46, 204, 113, 0.12);
        border: 1px solid rgba(46, 204, 113, 0.35);
        margin-bottom: 15px;
    }

    .subtitulo {
        color: #9CA3AF;
        font-size: 0.95rem;
        margin-top: -12px;
        margin-bottom: 25px;
    }
    </style>
    """,
    unsafe_allow_html=True
)


# =========================================================
# ENCABEZADO
# =========================================================

st.title("🎓 Asistente Académico Inteligente")

st.markdown(
    """
    <div class="subtitulo">
    Consulta normativa, calendario académico y recordatorios de Duoc UC.
    </div>
    """,
    unsafe_allow_html=True
)


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.header("⚙️ Capacidades")

    st.markdown(
        """
        <div class="estado-agente">
        🟢 <strong>Agente activo</strong><br>
        LangChain + RAG + Memoria
        </div>
        """,
        unsafe_allow_html=True
    )

    st.write("El agente puede:")

    st.markdown(
        """
        - 📚 Consultar normativa académica
        - 📅 Consultar calendario académico
        - 🧠 Mantener contexto conversacional
        - 💾 Guardar recordatorios
        - 🔎 Consultar información guardada
        - 🗑️ Eliminar recordatorios
        - 🛠️ Utilizar múltiples herramientas
        """
    )

    st.divider()

    if st.button(
        "🗑️ Limpiar conversación",
        use_container_width=True
    ):
        st.session_state.messages = []
        st.rerun()


# =========================================================
# HISTORIAL VISUAL
# =========================================================

if "messages" not in st.session_state:
    st.session_state.messages = []


for mensaje in st.session_state.messages:

    with st.chat_message(
        mensaje["role"]
    ):
        st.markdown(
            mensaje["content"]
        )


# =========================================================
# INPUT DEL USUARIO
# =========================================================

pregunta = st.chat_input(
    "Escribe tu consulta académica..."
)


# =========================================================
# PROCESAR CONSULTA
# =========================================================

if pregunta:

    st.session_state.messages.append(
        {
            "role": "user",
            "content": pregunta
        }
    )

    with st.chat_message("user"):
        st.markdown(pregunta)


    with st.chat_message("assistant"):

        with st.spinner(
            "Analizando consulta y seleccionando herramientas..."
        ):

            try:

                respuesta = preguntar_agente(
                    pregunta
                )

                st.markdown(
                    respuesta
                )

            except Exception as error:

                respuesta = (
                    "Ocurrió un error al procesar la consulta: "
                    f"{error}"
                )

                st.error(
                    respuesta
                )


    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": respuesta
        }
    )