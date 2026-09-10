import os
from dotenv import load_dotenv
from groq import Groq
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

load_dotenv()

# -------------------------
# 1. CARGAR EMBEDDINGS
# -------------------------

embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

# -------------------------
# 2. CARGAR VECTOR STORE
# -------------------------

vectorstore = FAISS.load_local(
    "vectorstore_duoc",
    embeddings,
    allow_dangerous_deserialization=True
)

# -------------------------
# 3. CLIENTE GROQ
# -------------------------

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

# -------------------------
# 4. FUNCIÓN RAG
# -------------------------

def responder_pregunta(pregunta):

    resultados = vectorstore.similarity_search(
        pregunta,
        k=5
    )

    contexto = ""

    for i, doc in enumerate(resultados, start=1):

        tipo = doc.metadata.get("tipo_fuente", "DESCONOCIDO")
        fuente = doc.metadata.get("source", "Sin fuente")
        pagina = doc.metadata.get("page_label")

        contexto += f"\n--- FUENTE {i} ---\n"
        contexto += f"Tipo: {tipo}\n"
        contexto += f"Fuente: {fuente}\n"

        if pagina:
            contexto += f"Página: {pagina}\n"

        contexto += f"Contenido:\n{doc.page_content}\n"

    prompt = f"""
Eres un asistente académico de Duoc UC.

Tu tarea es responder preguntas de estudiantes utilizando únicamente
la información presente en el CONTEXTO proporcionado.

REGLAS:
- Utiliza únicamente la información proporcionada en el CONTEXTO.
- No inventes información ni completes datos que no estén respaldados por las fuentes.
- Si la respuesta no aparece en el contexto, indica claramente que no tienes información suficiente para responder.
- Responde de forma clara, breve y precisa.
- Prioriza la información normativa del Reglamento Académico cuando corresponda.
- Utiliza el Centro de Ayuda para complementar con instrucciones prácticas.
- Al final de la respuesta incluye las fuentes utilizadas.
- Para documentos PDF indica nombre del documento y página.
- Para fuentes WEB indica que corresponde al Centro de Ayuda Duoc UC.

CONTEXTO:
{contexto}

PREGUNTA DEL ESTUDIANTE:
{pregunta}

RESPUESTA:
"""

    response = client.chat.completions.create(
        model=os.getenv("LLM_MODEL", "openai/gpt-oss-120b"),
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.1,
        max_tokens=700
    )

    print("\n=== RESPUESTA DEL ASISTENTE ===\n")
    print(response.choices[0].message.content)

    print("\n=== INFORMACIÓN TÉCNICA ===")
    print(f"Modelo: {response.model}")
    print(f"Tokens totales: {response.usage.total_tokens}")
    print(f"Tokens de entrada: {response.usage.prompt_tokens}")
    print(f"Tokens de salida: {response.usage.completion_tokens}")


# -------------------------
# 5. PRUEBA
# -------------------------

pregunta = "¿Cuál es el precio del estacionamiento de la sede Antonio Varas?"

responder_pregunta(pregunta)