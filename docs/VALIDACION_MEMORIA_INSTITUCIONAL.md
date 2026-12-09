# Corrección: memoria no sustituye tools institucionales

La causa era una aceptación incondicional del último mensaje del agente cuando no
había ToolMessages. El prompt exigía tools, pero el flujo no verificaba su cumplimiento.

Se agregó detección de intención y referencias del usuario; la validación posterior
compara tools esperadas con callbacks exitosos **de la interacción actual** y fuentes
identificadas por tool. Las preguntas anteriores resuelven referencias; sus respuestas
no se pasan como respaldo a las herramientas.

Si el agente omite una tool, se invoca directamente una vez. Se conservan los
callbacks de tokens, latencia y fallback. La respuesta sin respaldo se sustituye
también en el estado conversacional. No se repiten tools de recordatorios.

- `herramientas_faltantes_iniciales`: omisiones detectadas antes de reparar.
- `incidencias_resueltas: ["missing_tool"]`: omisión corregida antes de responder.
- `herramientas_faltantes`: obligaciones pendientes tras intentar completar.
- `herramientas_sin_fuentes`: tools sin respaldo documental de esta interacción.
- `reintentos_herramientas`: reparación acotada; separado de reintentos del modelo.
- `validacion_institucional`: verificada, bloqueada o no aplica. Verificada acredita
  cobertura de tools/fuentes; no certifica exactitud factual.

Si falta ejecución o fuente, la respuesta institucional no se entrega, la calidad
queda incorrecta y se registran `missing_tool`/`unsupported_answer`. Una excepción
conserva además el estado técnico de error. No se altera un fallo de cuota para
hacerlo parecer correcto.

Un candidato HIT institucional se revalida con ejecución de tools y se marca
`cache_hit=false`, `cache_candidate_hit=true`, `cache_status=revalidation_required`.
No puede atribuirse ahorro LLM a una interacción que sí llamó al modelo.

## Validaciones locales

20 tests pasan. Las regresiones cubren misma sesión con dos preguntas previas y un
modelo que intenta responder sin tools; solo una tool ejecutada; ausencia de fuentes;
fallo de la tool requerida; candidato HIT; referencias como “eso”; conservación de
tokens de las llamadas RAG forzadas. Se conserva la batería anterior de evaluación,
privacidad y fallback. AppTest carga app y dashboard sin excepciones.

```powershell
python -m unittest discover -s tests -v
python scripts/comprobar_memoria_institucional.py --pausa 90
```

La prueba real usa dos preguntas previas y luego la consulta multi-tool literal,
con la misma sesión, caché desactivada y evidencias nuevas sin borrar las anteriores.
Una primera ejecución quedó bloqueada por RateLimitError de calendario:
`trace-de16b629-7942-46e3-be8c-6573026938f6`. Haber intentado una tool no equivale
a haberla completado; la traza registra esa diferencia.

## Resultado de la repetición con Groq

Se repitió con 90 segundos entre preguntas, en la sesión
`validacion-memoria-d8bdeacae269437091f774ea16fab842`:

- Normativa previa: `trace-7aa65294-160c-4474-9de5-c60a0a02150a`, success.
- Calendario previo: `trace-a5b5f905-eff4-46aa-89b9-0676e03fc045`, success.
- Consulta multi-tool literal: `trace-fbcdee85-a2ae-4a8c-89f4-7d9c9fad2181`.

La última traza contiene `herramientas: ["consultar_normativa", "consultar_calendario"]`
y 10 entradas en `fuentes`, pero **no es una ejecución completa exitosa**:
`consultar_normativa` terminó y `consultar_calendario` recibió RateLimitError.
Por ello se registró `estado_tecnico=error`, `calidad=incorrecta`,
`herramientas_faltantes=["consultar_calendario"]`, `missing_tool` y
`validacion_institucional=bloqueada`. La respuesta desde memoria no se entregó.

El intervalo entre consultas no evita el límite acumulado dentro de una interacción
con varias llamadas. Queda pendiente confirmar esa misma prueba real completa con
cuota disponible suficiente. No se modificó `.env` ni se simularon resultados de Groq.
Los 20 tests locales sí verifican ejecución exitosa de ambas tools con historial,
incluyendo el caso donde el modelo omite ambas y el control las completa.

Evidencia exacta: [memoria_institucional.json](evidencias/memoria_institucional.json).
