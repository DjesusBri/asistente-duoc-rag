# Asistente Académico Duoc UC con RAG

Proyecto desarrollado para la asignatura ISY0101 – Ingeniería de Soluciones con Inteligencia Artificial.

El sistema implementa un asistente académico basado en LLM y RAG, capaz de responder consultas de estudiantes utilizando información oficial de Duoc UC.

## Fuentes de información

El sistema utiliza:

- Reglamento Académico Duoc UC 2026.
- Calendario Académico Base 2026.
- Artículos del Centro de Ayuda Duoc UC.

## Arquitectura general

El flujo principal del sistema es:

Pregunta del estudiante  
→ búsqueda semántica en FAISS  
→ recuperación de fragmentos relevantes  
→ construcción de contexto  
→ envío del contexto al LLM  
→ generación de respuesta basada en las fuentes

## Tecnologías utilizadas

- Python
- LangChain
- Hugging Face Embeddings
- Sentence Transformers
- FAISS
- Groq API
- BeautifulSoup
- PyPDF

## Modelo de embeddings

Se utiliza:

```text
sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2

Este modelo permite generar embeddings localmente y funciona adecuadamente con contenido en español.

LLM

El sistema utiliza Groq como proveedor del modelo de lenguaje.

Modelo utilizado:

openai/gpt-oss-120b

Estructura del proyecto
asistente-duoc-rag/
│
├── data/
│   ├── pdf/
│   └── web/
│       └── urls.txt
│
├── src/
│   ├── cargar_documentos.py
│   ├── cargar_web.py
│   ├── procesar_documentos.py
│   ├── crear_vectorstore.py
│   └── rag_con_llm.py
│
├── .env
├── .gitignore
├── README.md
└── requirements.txt
Instalación

Clonar el repositorio:

git clone URL_DEL_REPOSITORIO

Entrar a la carpeta:

cd asistente-duoc-rag

Instalar las dependencias:

pip install -r requirements.txt
Configuración de variables de entorno

Crear un archivo:

.env

Agregar:

GROQ_API_KEY=TU_API_KEY
LLM_MODEL=openai/gpt-oss-120b

La API Key no debe subirse al repositorio.

Crear la base vectorial

Ejecutar:

python src/crear_vectorstore.py

Este proceso:

Carga los documentos PDF.
Carga los artículos web.
Divide la información en chunks.
Genera embeddings.
Construye la base vectorial FAISS.
Ejecutar el asistente

Ejecutar:

python src/rag_con_llm.py

El sistema recuperará los fragmentos más relevantes y generará una respuesta utilizando únicamente el contexto proporcionado.

Parámetros del LLM

Actualmente se utiliza:

temperature=0.1
max_tokens=700

La temperatura baja favorece respuestas más consistentes y adecuadas para consultas académicas basadas en documentación oficial.

Comportamiento ante falta de información

El prompt indica al modelo que no debe inventar información.

Si la respuesta no se encuentra en el contexto recuperado, el asistente debe indicar que no dispone de información suficiente para responder.

Seguridad

El archivo .env está incluido en .gitignore para evitar publicar claves privadas.

La carpeta generada por FAISS:

vectorstore_duoc/

también se excluye del repositorio, ya que puede reconstruirse ejecutando crear_vectorstore.py.
