import sys
from pathlib import Path
import time

import pandas as pd
import streamlit as st


# =========================================================
# CONFIGURAR IMPORTS DEL PROYECTO
# =========================================================

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
AGENTE_DIR = SRC_DIR / "agente"

if str(SRC_DIR) not in sys.path:
    sys.path.append(str(SRC_DIR))

if str(AGENTE_DIR) not in sys.path:
    sys.path.append(str(AGENTE_DIR))


from agente.agente import preguntar_agente

from observabilidad.trazabilidad import (
    crear_session_id,
    crear_trace_id
)

from observabilidad.logger import registrar_evento

from observabilidad.metricas import (
    cargar_logs,
    calcular_metricas
)

from observabilidad.cache_semantica import (
    buscar_en_cache,
    guardar_en_cache
)


# =========================================================
# CONFIGURACIÓN DE PÁGINA
# =========================================================

st.set_page_config(
    page_title="Asistente Académico Duoc UC",
    page_icon="🎓",
    layout="wide"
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

    .info-sesion {
        font-size: 0.78rem;
        color: #9CA3AF;
        word-break: break-all;
    }

    </style>
    """,
    unsafe_allow_html=True
)


# =========================================================
# SESSION ID
# =========================================================

if "session_id" not in st.session_state:

    st.session_state.session_id = (
        crear_session_id()
    )


# =========================================================
# HISTORIAL
# =========================================================

if "messages" not in st.session_state:

    st.session_state.messages = []


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.header(
        "⚙️ Sistema"
    )

    st.markdown(
        """
        <div class="estado-agente">
        🟢 <strong>Agente activo</strong><br>
        LangChain + RAG + Memoria
        </div>
        """,
        unsafe_allow_html=True
    )


    st.markdown(
        """
        **Capacidades**

        - 📚 Normativa académica
        - 📅 Calendario académico
        - 🧠 Memoria conversacional
        - 💾 Recordatorios
        - 🛠️ Multi-tool
        - 🔍 Trazabilidad
        - 📊 Observabilidad
        - ⚡ Caché semántica
        """
    )


    st.divider()


    st.caption(
        "🔍 Sesión actual"
    )


    st.markdown(
        f"""
        <div class="info-sesion">
        <strong>Session ID:</strong><br>
        {st.session_state.session_id}
        </div>
        """,
        unsafe_allow_html=True
    )


    st.divider()


    if st.button(
        "🗑️ Limpiar conversación",
        use_container_width=True
    ):

        st.session_state.messages = []

        st.session_state.session_id = (
            crear_session_id()
        )

        st.rerun()


# =========================================================
# ENCABEZADO
# =========================================================

st.title(
    "🎓 Asistente Académico Inteligente"
)

st.markdown(
    """
    <div class="subtitulo">
    Agente académico Duoc UC con RAG,
    memoria, caché y observabilidad.
    </div>
    """,
    unsafe_allow_html=True
)


# =========================================================
# PESTAÑAS
# =========================================================

tab_chat, tab_dashboard = st.tabs(
    [
        "💬 Asistente",
        "📊 Observabilidad"
    ]
)


# =========================================================
# TAB 1 — CHAT
# =========================================================

with tab_chat:

    # -----------------------------------------------------
    # MOSTRAR HISTORIAL
    # -----------------------------------------------------

    for mensaje in st.session_state.messages:

        with st.chat_message(
            mensaje["role"]
        ):

            st.markdown(
                mensaje["content"]
            )


    # -----------------------------------------------------
    # INPUT
    # -----------------------------------------------------

    pregunta = st.chat_input(
        "Escribe tu consulta académica..."
    )


    # -----------------------------------------------------
    # PROCESAR CONSULTA
    # -----------------------------------------------------

    if pregunta:

        st.session_state.messages.append(
            {
                "role": "user",
                "content": pregunta
            }
        )


        with st.chat_message(
            "user"
        ):

            st.markdown(
                pregunta
            )


        # =================================================
        # TRAZABILIDAD
        # =================================================

        trace_id = crear_trace_id()

        inicio = time.perf_counter()

        herramientas_usadas = []

        cache_hit = False

        similitud_cache = None

        pregunta_cache = None


        # =================================================
        # RESPUESTA
        # =================================================

        with st.chat_message(
            "assistant"
        ):

            with st.spinner(
                "Analizando consulta..."
            ):

                try:

                    # =====================================
                    # BUSCAR EN CACHE
                    # =====================================

                    (
                        respuesta_cache,
                        similitud,
                        pregunta_cache
                    ) = buscar_en_cache(
                        pregunta
                    )


                    # =====================================
                    # CACHE HIT
                    # =====================================

                    if respuesta_cache:

                        respuesta = (
                            respuesta_cache
                        )

                        cache_hit = True

                        similitud_cache = round(
                            similitud,
                            4
                        )

                        herramientas_usadas = []


                    # =====================================
                    # CACHE MISS
                    # =====================================

                    else:

                        (
                            respuesta,
                            herramientas_usadas
                        ) = preguntar_agente(
                            pregunta,
                            thread_id=(
                                st.session_state.session_id
                            )
                        )


                        # Guardar respuesta
                        guardar_en_cache(
                            pregunta=pregunta,
                            respuesta=respuesta,
                            herramientas=(
                                herramientas_usadas
                            )
                        )


                    # =====================================
                    # LATENCIA
                    # =====================================

                    fin = time.perf_counter()

                    latencia_ms = (
                        fin - inicio
                    ) * 1000


                    # =====================================
                    # LOG EXITOSO
                    # =====================================

                    registrar_evento(
                        session_id=(
                            st.session_state.session_id
                        ),
                        trace_id=trace_id,
                        consulta=pregunta,
                        latencia_ms=latencia_ms,
                        estado="success",
                        herramientas=(
                            herramientas_usadas
                        ),
                        modelo=(
                            "openai/gpt-oss-120b"
                        ),
                        cache_hit=cache_hit,
                        similitud_cache=(
                            similitud_cache
                        )
                    )


                    # =====================================
                    # MOSTRAR RESPUESTA
                    # =====================================

                    st.markdown(
                        respuesta
                    )


                    # =====================================
                    # INFORMACIÓN TÉCNICA
                    # =====================================

                    with st.expander(
                        "🔍 Información de ejecución"
                    ):

                        st.write(
                            f"**Trace ID:** "
                            f"`{trace_id}`"
                        )


                        st.write(
                            f"**Latencia:** "
                            f"{latencia_ms / 1000:.2f} "
                            f"segundos"
                        )


                        st.write(
                            "**Estado:** ✅ Success"
                        )


                        st.write(
                            "**Modelo configurado:** "
                            "`openai/gpt-oss-120b`"
                        )


                        # =============================
                        # CACHE
                        # =============================

                        if cache_hit:

                            st.write(
                                "**Caché semántica:** "
                                "⚡ HIT"
                            )

                            st.write(
                                f"**Similitud:** "
                                f"{similitud_cache * 100:.2f}%"
                            )

                            st.write(
                                "**Llamada al LLM:** "
                                "Evitada"
                            )

                            if pregunta_cache:

                                st.write(
                                    "**Consulta similar encontrada:**"
                                )

                                st.caption(
                                    pregunta_cache
                                )


                        else:

                            st.write(
                                "**Caché semántica:** "
                                "MISS"
                            )

                            st.write(
                                "**Llamada al LLM:** "
                                "Ejecutada"
                            )


                        # =============================
                        # TOOLS
                        # =============================

                        if herramientas_usadas:

                            st.write(
                                "**Herramientas utilizadas:**"
                            )

                            for herramienta in herramientas_usadas:

                                st.write(
                                    f"- `{herramienta}`"
                                )

                        elif cache_hit:

                            st.write(
                                "**Herramientas utilizadas:** "
                                "No ejecutadas por reutilización "
                                "de caché"
                            )

                        else:

                            st.write(
                                "**Herramientas utilizadas:** "
                                "Ninguna"
                            )


                # =================================================
                # ERROR
                # =================================================

                except Exception as error:

                    fin = time.perf_counter()

                    latencia_ms = (
                        fin - inicio
                    ) * 1000


                    registrar_evento(
                        session_id=(
                            st.session_state.session_id
                        ),
                        trace_id=trace_id,
                        consulta=pregunta,
                        latencia_ms=latencia_ms,
                        estado="error",
                        error=str(error),
                        herramientas=(
                            herramientas_usadas
                        ),
                        modelo=(
                            "openai/gpt-oss-120b"
                        ),
                        cache_hit=cache_hit,
                        similitud_cache=(
                            similitud_cache
                        )
                    )


                    respuesta = (
                        "Ocurrió un error al procesar "
                        f"la consulta: {error}"
                    )


                    st.error(
                        respuesta
                    )


                    with st.expander(
                        "🔍 Información del error"
                    ):

                        st.write(
                            f"**Trace ID:** "
                            f"`{trace_id}`"
                        )

                        st.write(
                            f"**Latencia:** "
                            f"{latencia_ms / 1000:.2f} "
                            f"segundos"
                        )

                        st.write(
                            "**Estado:** ❌ Error"
                        )

                        st.write(
                            f"**Detalle:** `{error}`"
                        )


        # =================================================
        # GUARDAR RESPUESTA EN HISTORIAL
        # =================================================

        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": respuesta
            }
        )


# =========================================================
# TAB 2 — DASHBOARD
# =========================================================

with tab_dashboard:

    st.subheader(
        "📊 Dashboard de Observabilidad"
    )

    st.caption(
        "Métricas calculadas a partir de los "
        "registros reales de ejecución del agente."
    )


    # =====================================================
    # CARGAR DATOS
    # =====================================================

    metricas = calcular_metricas()

    df_logs = cargar_logs()


    # =====================================================
    # MÉTRICAS PRINCIPALES
    # =====================================================

    col1, col2, col3, col4 = st.columns(
        4
    )


    with col1:

        st.metric(
            "Consultas",
            metricas[
                "total_consultas"
            ]
        )


    with col2:

        st.metric(
            "Tasa de éxito",
            f"{metricas['tasa_exito']:.1f}%"
        )


    with col3:

        st.metric(
            "Latencia promedio",
            (
                f"{metricas['latencia_promedio_ms'] / 1000:.2f} s"
            )
        )


    with col4:

        st.metric(
            "Errores",
            metricas[
                "errores"
            ]
        )


    # =====================================================
    # SEGUNDA FILA
    # =====================================================

    col5, col6, col7 = st.columns(
        3
    )


    with col5:

        st.metric(
            "Sesiones",
            metricas[
                "sesiones"
            ]
        )


    with col6:

        st.metric(
            "Latencia máxima",
            (
                f"{metricas['latencia_maxima_ms'] / 1000:.2f} s"
            )
        )


    with col7:

        st.metric(
            "Tasa de error",
            f"{metricas['tasa_error']:.1f}%"
        )


    st.divider()


    # =====================================================
    # CACHE
    # =====================================================

    st.subheader(
        "⚡ Caché semántica"
    )


    cache1, cache2, cache3 = st.columns(
        3
    )


    with cache1:

        st.metric(
            "Cache HIT",
            metricas[
                "cache_hits"
            ]
        )


    with cache2:

        st.metric(
            "Tasa de reutilización",
            f"{metricas['tasa_cache']:.1f}%"
        )


    with cache3:

        st.metric(
            "Llamadas LLM evitadas",
            metricas[
                "llamadas_llm_evitadas"
            ]
        )


    st.divider()


    # =====================================================
    # SIN DATOS
    # =====================================================

    if df_logs.empty:

        st.info(
            "Aún no existen registros suficientes "
            "para generar gráficos."
        )


    else:

        # =================================================
        # LATENCIA
        # =================================================

        st.subheader(
            "⏱️ Latencia por consulta"
        )


        df_latencia = df_logs.copy()


        df_latencia[
            "latencia_segundos"
        ] = (
            df_latencia[
                "latencia_ms"
            ] / 1000
        )


        df_latencia[
            "consulta_numero"
        ] = range(
            1,
            len(df_latencia) + 1
        )


        st.line_chart(
            df_latencia.set_index(
                "consulta_numero"
            )[
                "latencia_segundos"
            ]
        )


        st.caption(
            "Cada punto representa una ejecución "
            "registrada del agente."
        )


        st.divider()


        # =================================================
        # USO DE HERRAMIENTAS
        # =================================================

        st.subheader(
            "🛠️ Uso de herramientas"
        )


        herramientas = metricas[
            "herramientas"
        ]


        if herramientas:

            df_tools = pd.DataFrame(
                list(
                    herramientas.items()
                ),
                columns=[
                    "Herramienta",
                    "Usos"
                ]
            )

            df_tools = df_tools.set_index(
                "Herramienta"
            )


            st.bar_chart(
                df_tools
            )


        else:

            st.info(
                "Aún no hay herramientas "
                "registradas."
            )


        st.divider()


        # =================================================
        # ESTADOS
        # =================================================

        st.subheader(
            "✅ Estado de ejecuciones"
        )


        estados = (
            df_logs[
                "estado"
            ]
            .value_counts()
            .reset_index()
        )


        estados.columns = [
            "Estado",
            "Cantidad"
        ]


        estados = estados.set_index(
            "Estado"
        )


        st.bar_chart(
            estados
        )


        st.divider()


        # =================================================
        # TRAZAS
        # =================================================

        st.subheader(
            "🔍 Trazas recientes"
        )


        columnas = [
            "timestamp",
            "trace_id",
            "consulta",
            "latencia_ms",
            "estado",
            "herramientas",
            "modelo",
            "cache_hit",
            "similitud_cache"
        ]


        columnas_disponibles = [
            columna
            for columna in columnas
            if columna in df_logs.columns
        ]


        df_tabla = (
            df_logs[
                columnas_disponibles
            ]
            .copy()
        )


        if (
            "latencia_ms"
            in df_tabla.columns
        ):

            df_tabla[
                "latencia_ms"
            ] = (
                df_tabla[
                    "latencia_ms"
                ].round(
                    2
                )
            )


        st.dataframe(
            df_tabla.sort_values(
                "timestamp",
                ascending=False
            ),
            use_container_width=True,
            hide_index=True
        )


        st.divider()


        # =================================================
        # RESUMEN
        # =================================================

        st.subheader(
            "🔎 Resumen de rendimiento"
        )


        latencia_promedio_s = (
            metricas[
                "latencia_promedio_ms"
            ] / 1000
        )


        latencia_maxima_s = (
            metricas[
                "latencia_maxima_ms"
            ] / 1000
        )


        st.write(
            f"**Latencia promedio:** "
            f"{latencia_promedio_s:.2f} segundos."
        )


        st.write(
            f"**Mayor latencia observada:** "
            f"{latencia_maxima_s:.2f} segundos."
        )


        st.write(
            f"**Tasa de éxito:** "
            f"{metricas['tasa_exito']:.1f}%."
        )


        st.write(
            f"**Respuestas reutilizadas desde caché:** "
            f"{metricas['cache_hits']}."
        )


        st.write(
            f"**Llamadas al LLM evitadas:** "
            f"{metricas['llamadas_llm_evitadas']}."
        )


        if herramientas:

            herramienta_mas_usada = max(
                herramientas,
                key=herramientas.get
            )


            st.write(
                "**Herramienta más utilizada:** "
                f"`{herramienta_mas_usada}` "
                f"({herramientas[herramienta_mas_usada]} usos)."
            )