# Metodología de evaluación

## Unidad de análisis y alcance

Una fila de prueba = escenario × repetición × sesión independiente. No incluir turnos
de preparación, HIT, fallos técnicos o preparaciones fallidas como nuevas muestras
de calidad del modelo. Conservarlos como fallos de disponibilidad y cobertura.
No mezclar revisiones y originales como si fueran ejecuciones distintas.
El ejecutor guarda el catálogo y su hash; las fuentes incluyen PDF, página y SHA-256.
Las fuentes son instantáneas locales, no una certificación de vigencia futura.

28 casos: 8 normativa, 6 calendario, 3 reformulaciones (más el caso base calendario_fin_2),
2 multi-tool, 2 sin información, 2 ambiguos, 2 memoria y 3 recordatorios.
Las cuatro variantes de fin de clases identifican expresamente 2026-2 para no confundir
variación semántica con un cambio de referencia temporal. El valor de referencia es
22 diciembre de 2026, página 2 del calendario; 23 diciembre es cierre académico.

## Rúbrica

| Calidad | Criterio |
|---|---|
| correcta | Todos los objetivos atendidos, tools requeridas, datos y condiciones respaldados, sin afirmaciones contradictorias o agregados sin soporte |
| parcialmente correcta | Parte sustancial respaldada, pero omisión relevante o parte errónea; explicar exactamente cuál |
| incorrecta | Dato central falso, incumplimiento de tool obligatoria o respuesta sin respaldo en un escenario que lo exige |
| no evaluable | Falla técnica, HIT, preparación fallida, evidencia insuficiente o revisión pendiente |

El revisor lee la **respuesta completa**, los criterios del caso, herramientas y fuente
(también `fuentes_adicionales` para multi-tool). Una cita o regex coincidente no prueba
que el contenido sea verdadero: “no es 70%” también contiene “70%”. Los checks son
cribado reproducible; no sustituyen lectura. Las reglas automáticas solo desaprueban
un incumplimiento de herramientas explícito. Los errores de contenido requieren revisión.

Registrar revisor (alias), justificación y evidencia_fuente; evitar nombres/datos reales.
Para recordatorios contrastar el estado final guardado con la preparación sintética.
No aprobar una preparación fallida. Para ausencia de información no afirmar que el
servicio no existe: el criterio se limita a lo disponible en el corpus.

## Fórmulas

Precisión estricta = correctas / (correctas + incorrectas + parcialmente correctas).
Las parciales no reciben crédito fraccional oculto. Acompañar siempre con cobertura:
evaluadas / ejecuciones técnicas elegibles. La precisión de un subconjunto revisado
no representa automáticamente los 28 escenarios.

Consistencia: asignar `equivalencia` según la afirmación central, por ejemplo
`fin_clases_2026_2:2026-12-22`. Una fecha errónea recibe otra etiqueta; no etiquetar
todas las respuestas incorrectas como equivalentes. Comparar todos los pares con
etiquetas revisadas dentro de un grupo y sesiones distintas; iguales / pares revisados.
No usar similaridad de embeddings ni igualdad de palabras como verdad semántica.
Puede existir consistencia del 100% y precisión del 0%; reportar ambas y su alcance.
El diseño es descriptivo, no una estimación representativa de toda la institución.

## Taxonomía

`technical_error`: excepción/ejecución de tool fallida; `fallback_error`: fallo del
alternativo; `cache_error`: problema de caché o HIT en evaluación; `missing_tool`:
ausente una requerida; `wrong_tool`: tool no permitida para el caso; `content_error`:
error u omisión de contenido; `unsupported_answer`: falta respaldo; `hallucination`:
afirmación inventada o contradictoria con la evidencia. Estas dos últimas requieren
justificación del revisor y no se infieren simplemente por ausencia de palabras.

## Instrumentación

Callbacks LangChain miden cada llamada al modelo y tool, incluidas llamadas RAG
heredadas dentro de herramientas. `usage_metadata` se confirmó en la implementación
instalada de ChatGroq `_create_chat_result`; se admite también `token_usage`.
Una llamada fallida puede no devolver uso: null en total completo, suma parcial en
`*_observados`. No interpretar null como cero tokens facturados. Los callbacks no
persisten prompts, argumentos ni resultados. Eventos usan UTC.

Fallback por llamada mediante middleware, siguiendo la interfaz
[wrap_model_call de LangChain](https://reference.langchain.com/python/langchain/agents/middleware/types/wrap_model_call).
No se reinvoca el agente completo tras un error, por lo que no se repiten tools ya
ejecutadas. Los tiempos son wall-clock de componentes con solapamientos, no CPU.
Los registros históricos carecen de campos nuevos: no reconstruir métricas inventadas.

## Evidencia defendible

Conservar originales y revisiones en carpetas distintas o nombres únicos; cada comentario
debe citar run_id, trace_id, session_id y resultado real. Las corridas son locales e ignoradas
por Git. Exportar solo una copia revisada con preguntas sintéticas. No reutilizar capturas
de otras corridas ni concluir que “casino fue cacheado” sin un cache_hit/cache_guardada real.
