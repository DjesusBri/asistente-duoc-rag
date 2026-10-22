import os
import json
from pathlib import Path

from pypdf import PdfReader
from dotenv import load_dotenv
from langchain.tools import tool
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_groq import ChatGroq



# =========================================================
# CONFIGURACIÓN GENERAL
# =========================================================

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]

VECTORSTORE_PATH = BASE_DIR / "vectorstore_duoc"

MEMORIA_DIR = BASE_DIR / "data" / "memoria"
MEMORIA_FILE = MEMORIA_DIR / "recordatorios.json"

EMBEDDING_MODEL = (
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

MODELO_LLM = os.getenv(
    "LLM_MODEL",
    "openai/gpt-oss-120b"
)


# =========================================================
# MODELO DE EMBEDDINGS Y VECTORSTORE
# =========================================================

def cargar_vectorstore():
    """
    Carga el vectorstore FAISS creado durante la EP1.
    """

    embeddings = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL
    )

    vectorstore = FAISS.load_local(
        str(VECTORSTORE_PATH),
        embeddings,
        allow_dangerous_deserialization=True
    )

    return vectorstore


vectorstore = cargar_vectorstore()


# =========================================================
# LLM PARA GENERACIÓN RAG CONTROLADA
# =========================================================

llm_rag = ChatGroq(
    model=MODELO_LLM,
    temperature=0.0
)


# =========================================================
# FUNCIONES DE MEMORIA PERSISTENTE
# =========================================================

def cargar_recordatorios():
    """
    Carga los recordatorios guardados en JSON.
    Además elimina duplicados existentes y reordena los IDs.
    """

    MEMORIA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if not MEMORIA_FILE.exists():
        return []

    try:
        with open(
            MEMORIA_FILE,
            "r",
            encoding="utf-8"
        ) as archivo:
            recordatorios = json.load(archivo)

    except (json.JSONDecodeError, OSError):
        return []

    # =====================================================
    # ELIMINAR DUPLICADOS
    # =====================================================

    recordatorios_unicos = []
    contenidos_vistos = set()

    for item in recordatorios:

        contenido = (
            item.get("contenido", "")
            .strip()
        )

        contenido_normalizado = (
            contenido.lower()
        )

        if (
            contenido
            and contenido_normalizado
            not in contenidos_vistos
        ):

            contenidos_vistos.add(
                contenido_normalizado
            )

            recordatorios_unicos.append(
                {
                    "id": len(recordatorios_unicos) + 1,
                    "contenido": contenido
                }
            )

    # Si encontramos duplicados,
    # sobrescribimos automáticamente el JSON limpio
    if recordatorios_unicos != recordatorios:

        guardar_recordatorios(
            recordatorios_unicos
        )

    return recordatorios_unicos


def guardar_recordatorios(recordatorios):
    """
    Guarda recordatorios en memoria persistente.
    """

    MEMORIA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        MEMORIA_FILE,
        "w",
        encoding="utf-8"
    ) as archivo:

        json.dump(
            recordatorios,
            archivo,
            ensure_ascii=False,
            indent=4
        )


# =========================================================
# TOOL 1 - CONSULTAR NORMATIVA
# =========================================================

@tool
def consultar_normativa(pregunta: str) -> str:
    """
    Consulta información académica oficial de Duoc UC.

    Utiliza esta herramienta cuando el usuario pregunte sobre
    reglamentos, asistencia, evaluaciones, inasistencias,
    justificaciones o procedimientos académicos.
    """

    documentos = vectorstore.similarity_search(
        pregunta,
        k=5
    )

    if not documentos:
        return (
            "No encontré información suficiente en las fuentes "
            "disponibles para responder esta consulta."
        )

    contexto = []

    for documento in documentos:
        metadata = documento.metadata

        fuente = metadata.get(
            "source",
            "Fuente no identificada"
        )

        pagina = metadata.get("page")

        tipo_fuente = metadata.get(
            "tipo_fuente",
            "Fuente"
        )

        descripcion_fuente = (
            f"{tipo_fuente}: {fuente}"
        )

        if pagina is not None:
            descripcion_fuente += (
                f" | Página {pagina + 1}"
            )

        contexto.append(
            f"FUENTE:\n"
            f"{descripcion_fuente}\n\n"
            f"CONTENIDO:\n"
            f"{documento.page_content}"
        )

    contexto_final = "\n\n---\n\n".join(contexto)

    prompt = f"""
Eres un asistente académico de Duoc UC.

Debes responder la pregunta utilizando EXCLUSIVAMENTE
la información contenida en el CONTEXTO proporcionado.

REGLAS OBLIGATORIAS:

- No utilices conocimiento externo.
- No inventes información.
- No agregues leyes que no aparezcan en el contexto.
- No agregues plataformas que no aparezcan en el contexto.
- No agregues autoridades que no aparezcan en el contexto.
- No agregues procedimientos que no aparezcan en el contexto.
- No agregues requisitos que no aparezcan en el contexto.
- No agregues documentos que no aparezcan en el contexto.
- No hagas recomendaciones propias.
- No inventes citas ni referencias.
- No utilices referencias del tipo 【1†L1-L4】.
- Si una fuente contiene una ruta específica,
  conserva exactamente esa ruta.
- Si un dato no está presente en el contexto,
  simplemente no lo menciones.
- Si la información recuperada no permite responder,
  indica claramente que no existe información suficiente.
- Responde en español.
- Responde de forma clara y breve.
- Al final indica únicamente las fuentes que realmente
  aparecen en el contexto utilizado.

PREGUNTA:

{pregunta}


CONTEXTO:

{contexto_final}
"""

    respuesta = llm_rag.invoke(prompt)

    return respuesta.content


# =========================================================
# TOOL 2 - CONSULTAR CALENDARIO
# =========================================================

@tool
def consultar_calendario(pregunta: str) -> str:
    """
    Consulta exclusivamente fechas, períodos e hitos del
    Calendario Académico oficial de Duoc UC.

    Utiliza esta herramienta para inicio o término de clases,
    períodos académicos, matrícula, exámenes y otros hitos
    definidos en el Calendario Académico.
    """

    archivos = list(
        (BASE_DIR / "data" / "pdf").glob("Calendario*.pdf")
    )

    if not archivos:
        return "No se encontró el archivo del Calendario Académico."

    calendario_path = archivos[0]

    lector = PdfReader(
        str(calendario_path)
    )

    paginas = []

    for numero, pagina in enumerate(
        lector.pages,
        start=1
    ):
        texto = pagina.extract_text() or ""

        paginas.append(
            f"PÁGINA {numero}\n{texto}"
        )

    contexto = "\n\n".join(
        paginas
    )

    prompt = f"""
Eres un asistente académico de Duoc UC.

Responde utilizando EXCLUSIVAMENTE el Calendario Académico
proporcionado en el contexto.

REGLAS:

- No inventes fechas.
- No uses conocimiento externo.
- Diferencia correctamente "Período Académico",
  "Período de Clases" y "Período de Exámenes".
- Si preguntan cuándo comienzan o terminan las clases,
  busca específicamente:
  "Período de Clases Temporada Académica Ordinaria".
- Identifica correctamente primer y segundo semestre.
- No sustituyas un período por otro.
- Responde de forma breve y clara.
- Indica al final que la fuente es el Calendario Académico 2026.

PREGUNTA:
{pregunta}

CALENDARIO:
{contexto}
"""

    respuesta = llm_rag.invoke(
        prompt
    )

    return respuesta.content


# =========================================================
# TOOL 3 - GUARDAR RECORDATORIO
# =========================================================

@tool
def guardar_recordatorio(
    recordatorio: str
) -> str:
    """
    Guarda información o recordatorios académicos
    proporcionados por el usuario.

    Utiliza esta herramienta cuando el usuario solicite
    recordar, guardar o registrar información académica.
    """

    recordatorios = cargar_recordatorios()

    texto_nuevo = recordatorio.strip().lower()

    for item in recordatorios:
        texto_existente = (
            item["contenido"]
            .strip()
            .lower()
        )

        if texto_existente == texto_nuevo:
            return (
                "Ese recordatorio ya estaba guardado: "
                f"{recordatorio}"
            )

    nuevo_recordatorio = {
        "id": len(recordatorios) + 1,
        "contenido": recordatorio.strip()
    }

    recordatorios.append(
        nuevo_recordatorio
    )

    guardar_recordatorios(
        recordatorios
    )

    return (
        "Recordatorio guardado correctamente: "
        f"{recordatorio.strip()}"
    )


# =========================================================
# TOOL 4 - CONSULTAR RECORDATORIOS
# =========================================================

@tool
def consultar_recordatorios() -> str:
    """
    Consulta los recordatorios académicos
    guardados anteriormente.

    Utiliza esta herramienta cuando el usuario pregunte
    por información que pidió guardar o recordar.
    """

    recordatorios = cargar_recordatorios()

    if not recordatorios:
        return (
            "No hay recordatorios académicos guardados."
        )

    resultados = []

    for recordatorio in recordatorios:

        resultados.append(
            f"{recordatorio['id']}. "
            f"{recordatorio['contenido']}"
        )

    return "\n".join(resultados)

@tool
def eliminar_recordatorio(
    id_recordatorio: int
) -> str:
    """
    Elimina un recordatorio académico guardado anteriormente
    utilizando su identificador numérico.

    Utiliza esta herramienta cuando el usuario solicite
    eliminar, borrar o quitar un recordatorio específico.
    """

    recordatorios = cargar_recordatorios()

    recordatorio_encontrado = None

    for item in recordatorios:
        if item["id"] == id_recordatorio:
            recordatorio_encontrado = item
            break

    if recordatorio_encontrado is None:
        return (
            f"No existe un recordatorio con ID "
            f"{id_recordatorio}."
        )

    recordatorios.remove(
        recordatorio_encontrado
    )

    # Reordenar IDs
    for i, item in enumerate(
        recordatorios,
        start=1
    ):
        item["id"] = i

    guardar_recordatorios(
        recordatorios
    )

    return (
        "Recordatorio eliminado correctamente: "
        f"{recordatorio_encontrado['contenido']}"
    )


# =========================================================
# PRUEBAS MANUALES
# =========================================================

if __name__ == "__main__":

    print(
        "\n=== PRUEBA CONSULTAR NORMATIVA ===\n"
    )

    resultado_normativa = (
        consultar_normativa.invoke(
            {
                "pregunta":
                "¿Cómo puedo justificar una "
                "inasistencia a una evaluación?"
            }
        )
    )

    print(resultado_normativa)

    print(
        "\n\n=== PRUEBA CONSULTAR CALENDARIO ===\n"
    )

    resultado_calendario = (
        consultar_calendario.invoke(
            {
                "pregunta":
                "¿Cuándo terminan las clases?"
            }
        )
    )

    print(resultado_calendario)

    print(
        "\n\n=== PRUEBA GUARDAR RECORDATORIO ===\n"
    )

    resultado_guardar = (
        guardar_recordatorio.invoke(
            {
                "recordatorio":
                "Tengo evaluación de Ingeniería "
                "de Soluciones con IA el viernes."
            }
        )
    )

    print(resultado_guardar)

    print(
        "\n\n=== PRUEBA CONSULTAR RECORDATORIOS ===\n"
    )

    resultado_recordatorios = (
        consultar_recordatorios.invoke({})
    )

    print(resultado_recordatorios)