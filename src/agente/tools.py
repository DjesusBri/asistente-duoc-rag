import re
from pathlib import Path

from pypdf import PdfReader
from dotenv import load_dotenv
from langchain.tools import tool
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from functools import lru_cache
from agente.modelos import invocar_rag
from agente.recordatorios import cargar_recordatorios, guardar_recordatorios, LOCK
from observabilidad.contexto import contexto
from seguridad.validacion_entrada import validar_entrada
from seguridad.sanitizacion import contiene_sensible
from seguridad.proteccion_prompt import REGLAS_DEFENSIVAS
from seguridad.proteccion_prompt import normalizar
from agente.recuperacion import buscar_articulos



# =========================================================
# CONFIGURACIÓN GENERAL
# =========================================================

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]

VECTORSTORE_PATH = BASE_DIR / "vectorstore_duoc"

EMBEDDING_MODEL = (
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

# =========================================================
# MODELO DE EMBEDDINGS Y VECTORSTORE
# =========================================================

@lru_cache(maxsize=1)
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

    validar_entrada(pregunta)
    documentos = cargar_vectorstore().similarity_search(
        pregunta,
        k=5
    )
    # Priorizar artículos íntegros sobre fragmentos cortados que pierden condiciones.
    documentos = buscar_articulos(pregunta) + documentos

    if not documentos:
        return (
            "No encontré información suficiente en las fuentes "
            "disponibles para responder esta consulta."
        )

    contexto()["fuentes"].extend({"source": str(d.metadata.get("source", "")), "page": d.metadata.get("page"), "tool": "consultar_normativa"} for d in documentos)
    fragmentos = []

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

        fragmentos.append(
            f"FUENTE:\n"
            f"{descripcion_fuente}\n\n"
            f"CONTENIDO:\n"
            f"{documento.page_content}"
        )

    contexto_final = "\n\n---\n\n".join(fragmentos)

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

    respuesta = invocar_rag(REGLAS_DEFENSIVAS + prompt)

    fuentes = '\n'.join(dict.fromkeys(str(Path(d.metadata.get('source', '')).name) for d in documentos))
    return respuesta.content + '\n\nDocumentos recuperados (no certifica exactitud):\n' + fuentes


# =========================================================
# TOOL 2 - CONSULTAR CALENDARIO
# =========================================================

@tool
def consultar_calendario(pregunta: str) -> str:
    """
    Consulta exclusivamente fechas, períodos e hitos del
    Calendario Académico oficial de Duoc UC.

    Utiliza esta herramienta para inicio o término de clases,
    períodos académicos, matrícula, exámenes, plazos de retiro de asignaturas,
    solicitudes de nota pendiente y otros hitos
    definidos en el Calendario Académico.
    """

    validar_entrada(pregunta)
    archivos = sorted(
        (BASE_DIR / "data" / "pdf").glob("Calendario*.pdf")
    )

    if not archivos:
        return "No se encontró el archivo del Calendario Académico."

    calendario_path = archivos[0]
    contexto()["fuentes"].append({"source": calendario_path.name, "page": None, "tool": "consultar_calendario"})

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

    texto_calendario = "\n\n".join(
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
{texto_calendario}
"""

    respuesta = invocar_rag(REGLAS_DEFENSIVAS + prompt)

    return respuesta.content + '\n\nDocumento consultado: ' + calendario_path.name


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

    validar_entrada(recordatorio)
    if not re.search(r'\b(guarda\w*|recuerda\w*|registra\w*|anota\w*)\b', normalizar(contexto().get('pregunta', ''))):
        raise ValueError('La solicitud actual no autoriza guardar recordatorios')
    if contiene_sensible(recordatorio):
        return "No guardo identificadores, contactos ni secretos en recordatorios."
    with LOCK:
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
            "id": max((r["id"] for r in recordatorios), default=0) + 1,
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

    with LOCK:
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

    if id_recordatorio < 1:
        raise ValueError('El ID debe ser positivo')
    if not re.search(r'\b(elimina\w*|borra\w*|quita\w*)\b', normalizar(contexto().get('pregunta', ''))):
        raise ValueError('La solicitud actual no autoriza eliminar recordatorios')
    with LOCK:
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
    from servicio import ejecutar_consulta
    from observabilidad.trazabilidad import crear_session_id
    sesion = crear_session_id()
    pregunta = input("Consulta de prueba: ")
    print(ejecutar_consulta(pregunta, sesion, disable_cache=True)["respuesta"])
