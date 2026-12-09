"""Panel complementario; conserva las gráficas técnicas existentes."""
import json
from pathlib import Path
import pandas as pd
import streamlit as st
from evaluacion.metricas_calidad import calcular_calidad


def mostrar_detalle(df):
    st.subheader('Calidad y alcance de la evaluación')
    archivos = sorted((Path(__file__).resolve().parents[2] / 'data/evaluacion/corridas').glob('*/resultados*.json'), reverse=True)
    if archivos:
        seleccionado = st.selectbox('Corrida o revisión (no se mezclan ejecuciones)', archivos, format_func=lambda p: f'{p.parent.name}/{p.name}')
        doc = json.loads(seleccionado.read_text(encoding='utf-8'))
        filas = doc['resultados']
        m = calcular_calidad(filas)
        for columna, clave in zip(st.columns(3), ['precision', 'consistencia', 'cobertura_revision']):
            valor = m[clave]
            porcentaje = f"{valor['porcentaje']:.1f}%" if valor['porcentaje'] is not None else 'No evaluable'
            columna.metric(clave.replace('_', ' ').capitalize(), porcentaje,
                           help=f"{valor['numerador']}/{valor['denominador']}")
            columna.caption(f"{valor['numerador']}/{valor['denominador']}")
        st.caption(f"Alcance: {len(doc['ids'])} escenarios, {doc['repeticiones']} repeticiones. Caché desactivada: {doc['cache_desactivada']}. Consistencia: pares de sesiones distintas con equivalencia revisada; no implica exactitud.")
        st.write({'calidades': m['calidades'], 'errores': m['errores'], 'fallos_tecnicos': m['fallos_tecnicos']})
        calidad_df = pd.DataFrame(filas)
        categoria = st.selectbox('Categoría de prueba', ['Todas'] + sorted(calidad_df['categoria'].unique()))
        if categoria != 'Todas':
            calidad_df = calidad_df[calidad_df['categoria'] == categoria]
        st.dataframe(calidad_df[[k for k in ['caso_id','trace_id','session_id','respuesta','estado_tecnico','calidad','herramientas','herramientas_esperadas','tipos_error'] if k in calidad_df]], hide_index=True)
    else:
        st.info('Sin corridas de evaluación. Precisión y consistencia: no evaluables (0/0).')
    if df.empty:
        return
    st.subheader('Performance y trazabilidad por componente')
    filtrado = df.copy()
    for col in ['session_id', 'modelo', 'estado']:
        if col in filtrado:
            valor = st.selectbox(f'Filtrar {col}', ['Todos'] + sorted(filtrado[col].dropna().astype(str).unique()), key=f'filtro_{col}')
            if valor != 'Todos':
                filtrado = filtrado[filtrado[col] == valor]
    if 'herramientas' in filtrado:
        herramientas = sorted({t for ts in filtrado['herramientas'] if isinstance(ts, list) for t in ts})
        herramienta = st.selectbox('Filtrar herramienta', ['Todas'] + herramientas)
        if herramienta != 'Todas':
            filtrado = filtrado[filtrado['herramientas'].map(lambda ts: isinstance(ts, list) and herramienta in ts)]
    st.caption(f'{len(filtrado)} de {len(df)} trazas. Los tiempos LLM están incluidos en agente/tools; no se suman como etapas excluyentes.')
    tiempos = [c for c in ['tiempo_cache_ms','tiempo_agente_ms','tiempo_llm_ms','tiempo_tools_ms'] if c in filtrado]
    if tiempos and not filtrado.empty:
        st.bar_chart(filtrado[tiempos].apply(pd.to_numeric, errors='coerce').mean())
    if 'tool_timings' in filtrado:
        tools = [dict(tool=k, duracion_ms=v) for d in filtrado['tool_timings'] if isinstance(d, dict) for k,v in d.items()]
        if tools:
            st.dataframe(pd.DataFrame(tools).groupby('tool')['duracion_ms'].agg(['count','mean','max']))
    if 'total_tokens' in filtrado:
        tokens = pd.to_numeric(filtrado['total_tokens'], errors='coerce').dropna()
        st.write(f'Tokens completos observados: {int(tokens.sum())}; promedio: {tokens.mean():.1f}' if len(tokens) else 'Tokens: sin mediciones completas.')
        st.caption(f'Cobertura de tokens: {len(tokens)}/{len(filtrado)} trazas. Null significa desconocido, no cero.')
    if 'total_tokens_observados' in filtrado:
        observados = pd.to_numeric(filtrado['total_tokens_observados'], errors='coerce').dropna()
        st.write(f'Tokens observados (incluye trazas con consumo parcial): {int(observados.sum())}.')
    columnas = [c for c in ['timestamp','session_id','trace_id','consulta','estado_tecnico','calidad','herramientas',
                           'herramientas_esperadas','herramientas_faltantes','herramientas_faltantes_iniciales',
                           'validacion_institucional','incidencias_resueltas','reintentos_herramientas',
                           'modelo','fallback_activado','cache_hit','latencia_ms',
                           'total_tokens','reintentos','memory_mb_before','memory_mb_after'] if c in filtrado]
    st.dataframe(filtrado[columnas], hide_index=True)
