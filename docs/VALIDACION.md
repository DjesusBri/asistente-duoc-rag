# Validación realizada el 9 de diciembre de 2026

Rama: `ep3-observabilidad`. No se hicieron commits ni push, no se modificó `.env`
ni se borraron recordatorios heredados, logs o corridas existentes.

## Comprobaciones locales

- Python 3.13.14: sintaxis/imports verificados con compileall.
- 13 pruebas unittest pasan, sin red: validación/redacción, logs mínimos, aislamiento
  y estabilidad de IDs, autorización de tools, política de caché, tokens desconocidos,
  calidad separada de success, exclusión de HIT, consistencia en sesiones independientes,
  revisión con evidencia, fallback forzado y fallido, fallback tras escritura sin duplicarla,
  multi-tool mediante LangGraph real con modelo simulado y recuperación de artículos 37/40/48.
- Catálogo: 28 escenarios y hashes de PDF válidos.
- Streamlit AppTest: carga de app/dashboard sin excepciones; entrada de inyección
  bloqueada antes de llamar al modelo. No sustituye una inspección visual manual.
- Auditor de secretos: ningún patrón conocido encontrado en archivos versionados,
  archivos nuevos o historial. `.env` permanece ignorado. No certifica ausencia de
  formatos desconocidos. `git diff --check` sin errores de espacios.
- psutil 7.2.2 instalado y métricas RSS disponibles.

## Corridas reales (Groq, datos sintéticos, sin caché)

| Run ID | Alcance | Resultado técnico |
|---|---|---|
| `20261209T114551Z_cc70826e` | 3 casos iniciales dentro del sandbox | 3 errores de conexión; se conserva la corrida fallida |
| `20261209T115839Z_c01e0fc1` | Calendario, casino y consulta ambigua | 3/3 ejecuciones técnicas completas; hubo fallback por cuota |
| `20261209T115927Z_0872a213` | 28 escenarios, una repetición | 24/28 completas, 4 errores por cuota; no equivale a 24 respuestas correctas |
| `20261209T120816Z_96e9ca82` | 6 casos tras mejorar recuperación; fallback 20B forzado | 5/6 completas, un error por cuota; persiste un missing_tool en multi_02 |
| `20261209T121252Z_b50fe3d1` | multi_02 con instrucción final de plazos | 1/1 completa, ambas tools ejecutadas, fallback real activado |

Los JSON/CSV completos se conservan en `data/evaluacion/corridas/<run_id>/`.
El complemento de artículos completos fue añadido después de iniciar la corrida de
28 casos: esa corrida mantiene en memoria el código anterior. No mezclar ambas
versiones para afirmar una precisión única. La última ampliación del prompt sobre
plazos se verificó en la corrida final de un caso: consultó normativa y calendario,
respondió Dirección de Carrera/Subdirección y el plazo del 9 de noviembre al 21 de
diciembre de 2026. Se contrastó con artículo 48 y calendario p. 2. No generalizar
un único resultado a todas las consultas multi-tool.

La corrida de 28 casos detectó errores reales sobre nota mínima, escala, reprobación
y autoridad que aprueba postergaciones. Las cuatro respuestas de esos casos en la
corrida posterior incluyen respectivamente 4,0; escala 1–7; siguiente período **en que
se imparta**; Dirección de Carrera y validación escrita de Subdirección. Estos datos
se contrastaron con artículos 37/39, 37, 40 y 48. Es evidencia de una corrección
localizada, no una estimación estadística de mejora global; también cambió el modelo.

## Casino y Calendario: no reconstruir el relato

- Casino, `trace-090785ea-0fb5-4f27-9f7a-f6d1bca9fc67`: declara no disponer del precio,
  no ejecuta tools y no usa caché. No hay evidencia de que inventara ni cacheara un precio.
- Calendario, `trace-5626452b-29a5-4774-b864-7a70b1d290c2`: solicita año, semestre e hito.
  No entrega un resumen de períodos. No usa caché.

Ver el [extracto exacto anonimizado](evidencias/ejecuciones_sinteticas.json), que conserva
run_id, session_id, trace_id, preguntas/respuestas reales y resultados seleccionados.
Los usuarios de estos escenarios son sesiones sintéticas; no representan estudiantes.

## Qué falta para una conclusión académica

1. Ejecutar la versión final en una ventana con cuota suficiente, idealmente aumentando
   `--pausa` a 60 o más segundos. Completar las tres repeticiones de los 28 casos y la
   revisión documental. La ejecución realizada de 28 casos tuvo una repetición; no se
   presenta como consistencia repetida validada.
2. Completar/importar plantillas de revisión. Las respuestas sin revisión permanecen
   `no evaluable`, incluso si un dato fue comprobado puntualmente. Las clasificaciones
   automáticas de missing_tool/wrong_tool no acreditan precisión general del contenido.
3. Repetir multi-tool: una corrida anterior omitió consultar_calendario y otra encontró
   rate limit; el caso final sí usó ambas tools con los datos esperados. La integración
   local y el fallback posterior a escritura también están probados; falta medir
   consistencia de esa planificación en más ejecuciones reales.
4. Verificar manualmente caché con la app, filtros/legibilidad del dashboard y casos de
   [la guía de pruebas](DECISIONES_Y_PRUEBAS.md). La política de caché e independencia
   están cubiertas por pruebas sin red, no por una medición de ahorro generalizada.
5. Acceso remoto del repositorio: se identificó el origin GitHub; el acceso web no permitió
   comprobar visibilidad/colaboradores y no hay `gh` disponible. Revisarlo en Settings.
   No se modificaron permisos. La falta de acceso web no demuestra que sea privado.

No se publica un porcentaje global de precisión ni consistencia empírica sin completar
estos pasos. El sistema ya puede calcularlos, guardar revisiones y mostrar denominadores.
