import sys
from pathlib import Path
import time

import altair as alt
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
    crear_trace_id,
)

from observabilidad.logger import registrar_evento

from observabilidad.metricas import (
    cargar_logs,
    calcular_metricas,
)

from observabilidad.cache_semantica import (
    buscar_en_cache,
    guardar_en_cache,
)


# =========================================================
# ESTILO DE GRÁFICOS
# =========================================================

AZUL = "#0B3B6F"
AMARILLO = "#E0A100"
VERDE = "#2E7D32"
ROJO = "#C62828"

ESTADOS = {
    "success": "Éxito",
    "error": "Error",
}


def estilo(grafico, altura=220):
    # Ejes y grilla discretos para que destaquen los datos
    return (
        grafico.properties(height=altura)
        .configure_axis(
            gridColor="#E6EAF1",
            domainColor="#C9D1DE",
            tickColor="#C9D1DE",
            labelColor="#5B6678",
            titleColor="#5B6678",
            labelFontSize=12,
            titleFontSize=12,
            labelLimit=260,
        )
        .configure_view(strokeWidth=0)
        .configure_legend(labelFontSize=12)
    )


def barras_horizontales(df, categoria, valor, color=None):
    # Barras ordenadas de mayor a menor con el número al final
    base = alt.Chart(df).encode(
        y=alt.Y(f"{categoria}:N", sort="-x", title=None),
        x=alt.X(f"{valor}:Q", title=None, axis=None),
        tooltip=[f"{categoria}:N", f"{valor}:Q"],
    )

    barras = base.mark_bar(
        cornerRadiusEnd=4,
        size=22,
        color=AZUL,
    )

    if color is not None:
        barras = barras.encode(color=color)

    numeros = base.mark_text(
        align="left",
        dx=6,
        color="#1C2433",
        fontSize=13,
        fontWeight="bold",
    ).encode(text=f"{valor}:Q")

    return estilo(
        barras + numeros,
        altura=max(90, 44 * len(df)),
    )

# =========================================================
# CONFIGURACIÓN DE PÁGINA
# =========================================================

st.set_page_config(
    page_title="Asistente Académico Duoc UC",
    page_icon="🎓",
    layout="wide",
)


# =========================================================
# ESTILOS
# =========================================================

st.markdown(
    """
    <style>

    .block-container {
        padding-top: 2.5rem;
        padding-bottom: 2rem;
        max-width: 1100px;
    }

    [data-testid="stSidebar"] {
        min-width: 280px;
        max-width: 280px;
    }

    /* Encabezado: banda marina con filete amarillo Duoc */
    .encabezado {
        background: #0B3B6F;
        color: #FFFFFF;
        border-radius: 0.9rem;
        padding: 1.6rem 1.9rem 1.4rem;
        margin-bottom: 1.2rem;
        border-bottom: 5px solid #FFB81C;
    }

    .encabezado h1 {
        color: #FFFFFF;
        font-size: 2.3rem;
        line-height: 1.1;
        padding: 0;
        margin: 0 0 0.35rem;
    }

    .encabezado p {
        color: #C9D6E8;
        font-size: 1rem;
        margin: 0;
        max-width: 60ch;
    }

    .estado-agente {
        padding: 0.7rem 0.85rem;
        border-radius: 0.6rem;
        background-color: rgba(255, 184, 28, 0.12);
        border-left: 3px solid #FFB81C;
        margin-bottom: 1rem;
        font-size: 0.92rem;
    }

    .info-sesion {
        font-size: 0.75rem;
        opacity: 0.75;
        word-break: break-all;
    }

    /* Pestañas */
    [data-baseweb="tab"] {
        font-size: 1rem;
    }

    /* Mensajes del chat: colores translúcidos para verse bien en tema claro y oscuro */
    [data-testid="stChatMessage"] {
        background: rgba(128, 140, 160, 0.07);
        border: 1px solid rgba(128, 140, 160, 0.22);
        border-radius: 0.8rem;
        padding: 0.9rem 1.1rem;
    }

    /* Tarjetas de métricas */
    [data-testid="stMetric"] {
        background: rgba(128, 140, 160, 0.07);
        border: 1px solid rgba(128, 140, 160, 0.22);
        border-left: 4px solid #FFB81C;
        border-radius: 0.6rem;
        padding: 0.9rem 1.1rem;
    }

    [data-testid="stMetricLabel"] {
        opacity: 0.75;
    }

    [data-testid="stMetricValue"] {
        font-weight: 700;
    }

    /* Botón de la barra lateral */
    [data-testid="stSidebar"] .stButton button {
        background: #FFB81C;
        color: #0B3B6F;
        border: none;
        font-weight: 700;
    }

    [data-testid="stSidebar"] .stButton button:hover {
        background: #FFC94D;
        color: #0B3B6F;
    }

    [data-testid="stSidebar"] .stButton button:focus-visible {
        outline: 2px solid #FFFFFF;
        outline-offset: 2px;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# SESSION ID
# =========================================================

if "session_id" not in st.session_state:
    st.session_state.session_id = crear_session_id()


# =========================================================
# HISTORIAL
# =========================================================

if "messages" not in st.session_state:
    st.session_state.messages = []


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.header("⚙️ Sistema")

    st.markdown(
        """
        <div class="estado-agente">
        🟢 <strong>Agente activo</strong><br>
        LangChain + RAG + Memoria
        </div>
        """,
        unsafe_allow_html=True,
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
        - 🔄 Fallback de modelo
        """
    )

    st.divider()

    st.caption("🔍 Sesión actual")

    st.markdown(
        f"""
        <div class="info-sesion">
        <strong>Session ID:</strong><br>
        {st.session_state.session_id}
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()

    if st.button(
        "🗑️ Limpiar conversación",
        use_container_width=True,
    ):

        st.session_state.messages = []

        st.session_state.session_id = crear_session_id()

        st.rerun()


# =========================================================
# ENCABEZADO
# =========================================================

st.markdown(
    """
    <div class="encabezado">
    <h1>Asistente Académico Duoc UC</h1>
    <p>Pregunta por la normativa, el calendario académico
    o tus recordatorios. Responde con documentos oficiales.</p>
    </div>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# PESTAÑAS
# =========================================================

tab_chat, tab_dashboard = st.tabs(
    [
        "💬 Asistente",
        "📊 Observabilidad",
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
                "content": pregunta,
            }
        )

        with st.chat_message("user"):
            st.markdown(pregunta)

        # =================================================
        # TRAZABILIDAD
        # =================================================

        trace_id = crear_trace_id()

        inicio = time.perf_counter()

        herramientas_usadas = []

        cache_hit = False

        similitud_cache = None

        pregunta_cache = None

        modelo_utilizado = None

        fallback_activado = False

        # =================================================
        # RESPUESTA
        # =================================================

        with st.chat_message("assistant"):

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
                        pregunta_cache,
                    ) = buscar_en_cache(
                        pregunta
                    )

                    # =====================================
                    # CACHE HIT
                    # =====================================

                    if respuesta_cache:

                        respuesta = respuesta_cache

                        cache_hit = True

                        similitud_cache = round(
                            similitud,
                            4,
                        )

                        herramientas_usadas = []

                    # =====================================
                    # CACHE MISS
                    # =====================================

                    else:

                        (
                            respuesta,
                            herramientas_usadas,
                            modelo_utilizado,
                            fallback_activado,
                        ) = preguntar_agente(
                            pregunta,
                            thread_id=(
                                st.session_state.session_id
                            ),
                        )

                        # Guardar respuesta
                        guardar_en_cache(
                            pregunta=pregunta,
                            respuesta=respuesta,
                            herramientas=(
                                herramientas_usadas
                            ),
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
                            "cache"
                            if cache_hit
                            else modelo_utilizado
                        ),
                        cache_hit=cache_hit,
                        similitud_cache=(
                            similitud_cache
                        ),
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

                        # =============================
                        # MODELO / FALLBACK
                        # =============================

                        if cache_hit:

                            st.write(
                                "**Modelo utilizado:** "
                                "Ninguno — respuesta desde caché"
                            )

                            st.write(
                                "**Fallback:** No requerido"
                            )

                        else:

                            st.write(
                                f"**Modelo utilizado:** "
                                f"`{modelo_utilizado}`"
                            )

                            if fallback_activado:

                                st.warning(
                                    "⚠️ Se activó el modelo "
                                    "de respaldo."
                                )

                                st.write(
                                    "**Fallback:** Activado"
                                )

                            else:

                                st.write(
                                    "**Fallback:** No requerido"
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
                                    "**Consulta similar "
                                    "encontrada:**"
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
                            modelo_utilizado
                            if modelo_utilizado
                            else "desconocido"
                        ),
                        cache_hit=cache_hit,
                        similitud_cache=(
                            similitud_cache
                        ),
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

                        if modelo_utilizado:

                            st.write(
                                f"**Modelo intentado:** "
                                f"`{modelo_utilizado}`"
                            )

                        if fallback_activado:

                            st.write(
                                "**Fallback:** Activado"
                            )

        # =================================================
        # GUARDAR RESPUESTA EN HISTORIAL
        # =================================================

        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": respuesta,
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
            ],
        )

    with col2:

        st.metric(
            "Tasa de éxito",
            f"{metricas['tasa_exito']:.1f}%",
        )

    with col3:

        st.metric(
            "Latencia promedio",
            (
                f"{metricas['latencia_promedio_ms'] / 1000:.2f} s"
            ),
        )

    with col4:

        st.metric(
            "Errores",
            metricas[
                "errores"
            ],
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
            ],
        )

    with col6:

        st.metric(
            "Latencia máxima",
            (
                f"{metricas['latencia_maxima_ms'] / 1000:.2f} s"
            ),
        )

    with col7:

        st.metric(
            "Tasa de error",
            f"{metricas['tasa_error']:.1f}%",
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
            ],
        )

    with cache2:

        st.metric(
            "Tasa de reutilización",
            f"{metricas['tasa_cache']:.1f}%",
        )

    with cache3:

        st.metric(
            "Llamadas LLM evitadas",
            metricas[
                "llamadas_llm_evitadas"
            ],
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

        df_latencia["Consulta n°"] = range(
            1,
            len(df_latencia) + 1,
        )

        df_latencia["Segundos"] = (
            df_latencia["latencia_ms"] / 1000
        ).round(2)

        df_latencia["Resultado"] = df_latencia[
            "estado"
        ].map(ESTADOS).fillna(df_latencia["estado"])

        promedio_s = metricas["latencia_promedio_ms"] / 1000

        linea = alt.Chart(df_latencia).mark_line(
            color=AZUL,
            strokeWidth=2,
        ).encode(
            x=alt.X(
                "Consulta n°:Q",
                axis=alt.Axis(tickMinStep=1, format="d"),
            ),
            y=alt.Y("Segundos:Q", title="Segundos"),
        )

        puntos = alt.Chart(df_latencia).mark_circle(
            size=90,
            opacity=1,
        ).encode(
            x="Consulta n°:Q",
            y="Segundos:Q",
            color=alt.Color(
                "Resultado:N",
                scale=alt.Scale(
                    domain=list(ESTADOS.values()),
                    range=[VERDE, ROJO],
                ),
                legend=alt.Legend(orient="top", title=None),
            ),
            tooltip=[
                alt.Tooltip("Consulta n°:Q"),
                alt.Tooltip("consulta:N", title="Pregunta"),
                alt.Tooltip("Segundos:Q", format=".2f"),
                alt.Tooltip("Resultado:N"),
            ],
        )

        regla = alt.Chart(
            pd.DataFrame({"y": [promedio_s]})
        ).mark_rule(
            color=AMARILLO,
            strokeDash=[6, 4],
            strokeWidth=2,
        ).encode(y="y:Q")

        etiqueta_promedio = alt.Chart(
            pd.DataFrame(
                {
                    "y": [promedio_s],
                    "texto": [f"Promedio {promedio_s:.2f} s"],
                }
            )
        ).mark_text(
            align="left",
            dx=6,
            dy=-8,
            color="#5B6678",
            fontSize=12,
        ).encode(
            y="y:Q",
            x=alt.value(0),
            text="texto:N",
        )

        st.altair_chart(
            estilo(
                linea + puntos + regla + etiqueta_promedio,
                altura=300,
            ),
            use_container_width=True,
        )

        st.caption(
            "Cada punto es una pregunta al agente; la línea "
            "amarilla marca el tiempo promedio. Pasa el mouse "
            "sobre un punto para ver la pregunta."
        )

        st.divider()

        # =================================================
        # HERRAMIENTAS Y ESTADOS
        # =================================================

        herramientas = metricas[
            "herramientas"
        ]

        col_tools, col_estados = st.columns(2)

        with col_tools:

            st.subheader(
                "🛠️ Uso de herramientas"
            )

            if herramientas:

                df_tools = pd.DataFrame(
                    list(herramientas.items()),
                    columns=["Herramienta", "Usos"],
                )

                st.altair_chart(
                    barras_horizontales(
                        df_tools,
                        "Herramienta",
                        "Usos",
                    ),
                    use_container_width=True,
                )

            else:

                st.info(
                    "Aún no hay herramientas "
                    "registradas."
                )

        with col_estados:

            st.subheader(
                "✅ Resultado de ejecuciones"
            )

            estados = (
                df_logs["estado"]
                .map(ESTADOS)
                .fillna(df_logs["estado"])
                .value_counts()
                .reset_index()
            )

            estados.columns = [
                "Resultado",
                "Cantidad",
            ]

            st.altair_chart(
                barras_horizontales(
                    estados,
                    "Resultado",
                    "Cantidad",
                    color=alt.Color(
                        "Resultado:N",
                        scale=alt.Scale(
                            domain=list(ESTADOS.values()),
                            range=[VERDE, ROJO],
                        ),
                        legend=None,
                    ),
                ),
                use_container_width=True,
            )

        st.divider()

        # =================================================
        # MODELOS UTILIZADOS
        # =================================================

        st.subheader(
            "🤖 Modelos utilizados"
        )

        if "modelo" in df_logs.columns:

            modelos = (
                df_logs["modelo"]
                .fillna("desconocido")
                .replace({"cache": "Caché (sin modelo)"})
                .value_counts()
                .reset_index()
            )

            modelos.columns = [
                "Modelo",
                "Ejecuciones",
            ]

            st.altair_chart(
                barras_horizontales(
                    modelos,
                    "Modelo",
                    "Ejecuciones",
                ),
                use_container_width=True,
            )

        else:

            st.info(
                "Aún no hay información "
                "de modelos registrada."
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
            "similitud_cache",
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
                ] / 1000
            ).round(2)

        if "estado" in df_tabla.columns:

            df_tabla["estado"] = (
                df_tabla["estado"]
                .map(ESTADOS)
                .fillna(df_tabla["estado"])
            )

        st.dataframe(
            df_tabla.sort_values(
                "timestamp",
                ascending=False,
            ),
            use_container_width=True,
            hide_index=True,
            column_order=[
                "timestamp",
                "consulta",
                "latencia_ms",
                "estado",
                "modelo",
                "cache_hit",
                "similitud_cache",
                "herramientas",
                "trace_id",
            ],
            column_config={
                "timestamp": st.column_config.DatetimeColumn(
                    "Fecha y hora",
                    format="DD/MM/YYYY HH:mm",
                ),
                "trace_id": "Trace ID",
                "consulta": st.column_config.TextColumn(
                    "Pregunta",
                    width="large",
                ),
                "latencia_ms": st.column_config.NumberColumn(
                    "Latencia",
                    format="%.2f s",
                ),
                "estado": "Resultado",
                "herramientas": "Herramientas",
                "modelo": "Modelo",
                "cache_hit": st.column_config.CheckboxColumn(
                    "Desde caché",
                ),
                "similitud_cache": st.column_config.ProgressColumn(
                    "Similitud caché",
                    min_value=0,
                    max_value=1,
                    format="percent",
                ),
            },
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
                key=herramientas.get,
            )

            st.write(
                "**Herramienta más utilizada:** "
                f"`{herramienta_mas_usada}` "
                f"({herramientas[herramienta_mas_usada]} usos)."
            )