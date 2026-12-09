# Asistente Académico Duoc UC — EP3 / EFT

Asistente en Python 3.13, Streamlit, LangChain/LangGraph y Groq. Conserva RAG con
FAISS, cinco herramientas, memoria conversacional, recordatorios, caché y fallback.
La observabilidad técnica se separa de la evaluación de contenido: **success no significa correcta**.

## Instalación y ejecución (PowerShell, desde la raíz)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env  # Solo al instalar; no sobrescribir un .env existente
```

Completar `GROQ_API_KEY` en `.env`, sin compartirla. Se verificó con Python 3.13.14,
langchain 1.4.0, langchain-core 1.6.2, langchain-groq 1.1.3 y langgraph 1.2.11.
Estas dependencias centrales están fijadas; las demás se resuelven con pip.
La primera descarga de embeddings requiere internet y espacio local.

```powershell
python src/crear_vectorstore.py  # Solo si falta el índice o cambian las fuentes
python -m streamlit run app.py
```

Abrir `http://127.0.0.1:8501`. Se enlaza a localhost para uso académico local.
No publicar en una interfaz de red sin autenticación y control de acceso externo.
Para terminal:

```powershell
$env:PYTHONPATH = 'src'
python -m agente.agente
```

## Arquitectura

`app.py` y el ejecutor de evaluación → `src/servicio.py` → validación → caché →
agente LangGraph con `InMemorySaver` → tools → FAISS/PDF y generación RAG →
validación de salida → JSONL. El dashboard consume logs y corridas independientes.
Los modelos y embeddings se cargan cuando se necesitan, no al dibujar la interfaz.

| Ruta | Responsabilidad |
|---|---|
| `src/agente/agente.py` | Prompt, planificación, memoria y presentación de tools |
| `src/agente/tools.py` | Normativa, calendario, guardar/consultar/eliminar recordatorios |
| `src/agente/modelos.py` | Groq y fallback por llamada, sin repetir acciones del agente |
| `src/agente/recuperacion.py` | Complemento léxico con artículos completos para evitar condiciones cortadas |
| `src/agente/recordatorios.py` | Archivos aislados por sesión, escritura atómica |
| `src/observabilidad/` | Callbacks, logs, caché, métricas y dashboard |
| `src/seguridad/` | Validación, detección básica de inyección y redacción |
| `src/evaluacion/` | Catálogo, ejecución, revisión y métricas de calidad |
| `data/evaluacion/casos_prueba.json` | 28 escenarios con criterios y fuentes locales |
| `tests/` | Pruebas reproducibles sin red ni claves |
| `docs/` | Metodología, decisiones y evidencias |

Embeddings: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`.
Fuentes: reglamento y calendario 2026 en `data/pdf`, más artículos oficiales listados
en `data/web/urls.txt`. El catálogo verifica SHA-256 de los PDF para detectar cambios.
El corpus 2026 no acredita información de otros años. Revisar y reconstruir el índice
cuando cambien las fuentes. Solo cargar un FAISS creado localmente y confiable:
su archivo pickle usa deserialización y no debe provenir de terceros.

## Configuración

| Variable | Valor predeterminado / efecto |
|---|---|
| `GROQ_API_KEY` | Obligatoria para consultas reales |
| `LLM_MODEL` | `openai/gpt-oss-120b` |
| `LLM_MODEL_FALLBACK` | `openai/gpt-oss-20b` |
| `FORCE_MODEL_FALLBACK` | `false`; `true` omite principal y desactiva caché |
| `EVALUATION_DISABLE_CACHE` | `false`; `true` impide lectura y escritura |
| `LOG_QUERIES` | `false`; omite texto por defecto, `true` conserva texto con patrones redactados |

El fallback existe tanto en planificación como en generación RAG. Se registra modelo
por llamada, causa y reintentos. SDK `max_retries=0`; un fallo intenta una vez el
alternativo, con timeout de 60 s por llamada. Los errores de cuotas también pueden
afectar al fallback. El modo forzado prueba selección del alternativo; las pruebas
unitarias simulan además fallo del principal y de ambos modelos.

## Pruebas sin red

```powershell
python -m compileall -q src app.py tests
python -m unittest discover -s tests -v
python src/evaluacion/ejecutar_evaluacion.py --validar
python scripts/auditar_secretos.py
```

## Evaluación real y reproducible

Requiere red y cuota Groq; consume tokens. Por defecto: 28 casos × 3 repeticiones,
15 segundos entre escenarios, caché desactivada por parámetro independiente del `.env`.
Cada caso/repetición usa una sesión y thread nuevos. Solo los turnos de preparación
de memoria comparten sesión con su prueba. Sus trazas se guardan separadas y no
entran en el denominador. Los recordatorios de prueba tienen almacenamiento propio.

```powershell
python src/evaluacion/ejecutar_evaluacion.py
python src/evaluacion/ejecutar_evaluacion.py --ids casino calendario_ambiguo --repeticiones 3
python src/evaluacion/ejecutar_evaluacion.py --ids calendario_fin_2 reformulacion_1 reformulacion_2 reformulacion_3 --repeticiones 3
python src/evaluacion/ejecutar_evaluacion.py --ids calendario_fin_2 --repeticiones 1 --force-fallback
```

Cada corrida crea `data/evaluacion/corridas/<UTC_uuid>/` con JSON, CSV y plantilla de
revisión. No borra corridas anteriores; guarda progresivamente después de cada caso.
Conservar JSON como evidencia principal: el CSV neutraliza fórmulas de planillas.
Quedan versiones, commit, catálogo, trace_id, session_id, respuesta real redactada,
tools, fuentes recuperadas, estado final de recordatorios sintéticos, tiempos y tokens.

Las regex verifican datos orientativos, **no otorgan por sí solas calidad correcta**.
Una tool obligatoria ausente o una tool indebida sí incumple un criterio explícito.
El resto queda `no evaluable` hasta contrastar contenido con la fuente. Editar una
copia de `revisiones_plantilla.json`, indicando calidad, revisor, justificación,
evidencia (página/artículo), errores y etiqueta `equivalencia` para grupos comparables:

```powershell
python src/evaluacion/ejecutar_evaluacion.py --revisar data/evaluacion/corridas/ID/resultados_evaluacion.json --revisiones data/evaluacion/corridas/ID/revisiones_plantilla.json
```

Se crea otro JSON/CSV, conservando los originales. No se genera ninguna evaluación
ficticia ni se aprueba automáticamente una respuesta por tener palabras clave.
Ver [metodología y rúbrica](docs/METODOLOGIA.md).

## Interpretación del dashboard

- Métricas técnicas: consultas, sesiones, éxito/error técnico, latencias, tools y modelos.
- Calidad por corrida/revisión seleccionada: precisión estricta = correctas / evaluadas;
  parciales e incorrectas permanecen en el denominador. Se muestra cobertura de revisión.
- Consistencia = pares semánticamente equivalentes / pares revisados de sesiones distintas.
  Una respuesta puede ser consistentemente incorrecta. Se muestran numerador y denominador.
- Cache HIT y fallos técnicos se excluyen de precisión del modelo; se reportan aparte.
  Un denominador cero se muestra como no evaluable, nunca 0% o 100% arbitrario.
- Las tablas de performance se filtran por sesión, modelo, tool y estado; calidad por categoría.
  El filtro de categoría limita la tabla; los indicadores de calidad conservan el alcance de la corrida.
- Tiempos de tools y LLM son sumas de llamadas, potencialmente concurrentes; incluyen tiempos
  anidados y **no se suman** para reconstruir la latencia total. Reintentos miden tiempo del alternativo.
- Tokens vienen de `AIMessage.usage_metadata` o `llm_output.token_usage`, incluyendo llamadas RAG.
  Si alguna llamada no informa consumo, el total completo es `null`; `_observados` es suma parcial.
- RSS antes/después mide el proceso compartido, no la memoria exclusiva de una sesión ni el pico.
- “Llamadas LLM evitadas” histórico cuenta HIT: límite inferior de invocaciones evitadas,
  no cantidad exacta de llamadas internas ahorradas. No sirve como prueba de calidad.

## Caché y privacidad

**Validación institucional por interacción:** la intención actual y las referencias
a preguntas anteriores determinan las tools obligatorias. Después del agente se
contrastan con callbacks de ejecución de esa consulta y fuentes identificadas por tool.
Si falta alguna, se invoca directamente una vez, con los mismos callbacks, sin repetir
acciones personales. Se conserva `herramientas_faltantes_iniciales` y el incidente
`missing_tool` en `incidencias_resueltas` cuando se completa. Si no se logra completar,
se bloquea la respuesta, se registra `missing_tool`/`unsupported_answer` en `tipos_error`
y la calidad no se marca correcta. `verificada` significa cobertura de tools/fuentes,
no una certificación factual de la respuesta.

Un candidato de caché institucional también requiere ejecutar las tools en esa
interacción: se registra `cache_candidate_hit=true`, `cache_hit=false` y
`cache_status=revalidation_required`; no se contabiliza como llamada LLM evitada.
Los archivos y la API de caché se conservan. Este control prevalece sobre la
reutilización inmediata descrita en las evidencias anteriores.

Prueba real con dos preguntas previas en la misma sesión:

```powershell
python scripts/comprobar_memoria_institucional.py --pausa 60
```

La detección de intención usa reglas del dominio y antecedentes del usuario para
referencias explícitas; no utiliza las respuestas anteriores como fuentes. Ampliar
sus reglas y tests ante formulaciones nuevas no cubiertas.

La nueva caché no reutiliza el archivo legado. Solo admite consultas institucionales
autocontenidas sin patrones personales, con tools de normativa/calendario y referencia
a documentos recuperados, sin errores ni negativas. Solo inserta respuestas de un
turno sin historial. Se limita a **session**, 200 entradas, TTL de una hora e invalidación
por versión de archivos. No se comparte contenido entre sesiones.

Se mantiene cálculo semántico, con umbral 0,98 y coincidencia textual normalizada
adicional: similitud por sí sola no demuestra equivalencia entre fechas, negaciones
o preguntas distintas. Esta decisión sacrifica reutilización de paráfrasis por seguridad.
La presencia de fuente recuperada es un filtro estructural, no una certificación de verdad.
Durante evaluación no se lee ni escribe caché, aunque la respuesta resulte correcta.

Los recordatorios heredados en `data/memoria/recordatorios.json` quedan intactos y
no se asignan automáticamente a nuevas sesiones porque no contienen propietario.
Limpiar conversación crea una sesión nueva y elimina su memoria conversacional;
no borra archivos personales. No hay identidad persistente entre navegadores ni autenticación.
Los archivos de sesión son privados localmente y no se versionan; establecer retención
y acceso del sistema operativo antes de un despliegue compartido.

## Seguridad y límites

Entrada limitada a 4000 caracteres; patrones evidentes de prompt injection bloqueados
antes del modelo; redacción de emails, RUT, teléfonos chilenos y formatos conocidos de
tokens, además de valores secretos del entorno. Los logs omiten consulta por defecto y
no guardan respuestas ni mensajes completos de excepciones. Las tools no exponen shell,
variables de entorno ni rutas elegidas por el modelo. Guardar/eliminar requiere intención
explícita en la consulta actual y no acepta IDs negativos. IDs restantes no se renumeran.

Estos son controles básicos: no detectan toda información personal, nombres libres,
codificaciones ni inyecciones indirectas. La detección de texto no garantiza confidencialidad
del prompt. No incluir secretos en prompts o documentos. No se debe presentar esta app
como segura para datos sensibles o servicio multiusuario público sin autenticación, revisión
de permisos, cifrado en reposo cuando corresponda y política de retención.

`.env`, claves Streamlit, cachés, logs, recordatorios y corridas se ignoran. El auditor
informa archivos, nunca claves, y cubre patrones conocidos en archivos versionados e historial.
La visibilidad y colaboradores del repositorio deben verificarse en GitHub Settings.

## Evidencias y guardado en Git

Consultar [decisiones y pruebas manuales](docs/DECISIONES_Y_PRUEBAS.md) y
[validación realizada](docs/VALIDACION.md). Publicar solo evidencias sintéticas revisadas,
con trace_id y respuesta exacta; no cambiar el relato para que coincida con una expectativa.

```powershell
git status --short
git diff --check
git add app.py requirements.txt .gitignore .env.example .streamlit/config.toml src tests scripts data/evaluacion/casos_prueba.json docs README.md
git diff --cached --stat
git commit -m "Mejora observabilidad, evaluacion reproducible y aislamiento de sesiones"
git push origin ep3-observabilidad
```

El agente no realiza commit ni push automáticamente.
