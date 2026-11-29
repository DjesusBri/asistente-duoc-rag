import json
from pathlib import Path

import numpy as np
from langchain_huggingface import HuggingFaceEmbeddings


# =========================================================
# CONFIGURACIÓN
# =========================================================

BASE_DIR = Path(__file__).resolve().parents[2]

CACHE_DIR = BASE_DIR / "data" / "cache"
CACHE_FILE = CACHE_DIR / "cache_semantica.json"

CACHE_DIR.mkdir(
    parents=True,
    exist_ok=True
)

MODELO_EMBEDDINGS = (
    "sentence-transformers/"
    "paraphrase-multilingual-MiniLM-L12-v2"
)

# 94% de similitud mínima
UMBRAL_SIMILITUD = 0.94


# =========================================================
# EMBEDDINGS
# =========================================================

embeddings = HuggingFaceEmbeddings(
    model_name=MODELO_EMBEDDINGS
)


# =========================================================
# CARGAR CACHE
# =========================================================

def cargar_cache():

    if not CACHE_FILE.exists():
        return []

    try:

        with open(
            CACHE_FILE,
            "r",
            encoding="utf-8"
        ) as archivo:

            datos = json.load(
                archivo
            )

            if isinstance(
                datos,
                list
            ):
                return datos

    except (
        json.JSONDecodeError,
        OSError
    ):
        pass

    return []


# =========================================================
# GUARDAR CACHE
# =========================================================

def guardar_cache(datos):

    with open(
        CACHE_FILE,
        "w",
        encoding="utf-8"
    ) as archivo:

        json.dump(
            datos,
            archivo,
            ensure_ascii=False,
            indent=2
        )


# =========================================================
# SIMILITUD COSENO
# =========================================================

def similitud_coseno(
    vector_a,
    vector_b
):

    a = np.array(
        vector_a,
        dtype=float
    )

    b = np.array(
        vector_b,
        dtype=float
    )

    denominador = (
        np.linalg.norm(a)
        * np.linalg.norm(b)
    )

    if denominador == 0:
        return 0.0

    return float(
        np.dot(a, b)
        / denominador
    )


# =========================================================
# DEFINIR CONSULTAS CACHEABLES
# =========================================================

def es_consulta_cacheable(
    pregunta: str
):

    texto = pregunta.lower()

    palabras_no_cacheables = [
        "recuerda",
        "recordatorio",
        "recordatorios",
        "guarda",
        "guardar",
        "elimina",
        "eliminar",
        "borra",
        "borrar",
        "olvida",
        "mi examen",
        "mi prueba",
        "mis recordatorios",
    ]

    for palabra in palabras_no_cacheables:

        if palabra in texto:
            return False

    return True


# =========================================================
# BUSCAR EN CACHE
# =========================================================

def buscar_en_cache(
    pregunta: str
):

    if not es_consulta_cacheable(
        pregunta
    ):
        return (
            None,
            0.0,
            None
        )

    datos = cargar_cache()

    if not datos:
        return (
            None,
            0.0,
            None
        )

    embedding_pregunta = (
        embeddings.embed_query(
            pregunta
        )
    )

    mejor_similitud = 0.0
    mejor_registro = None

    for registro in datos:

        embedding_guardado = (
            registro.get(
                "embedding"
            )
        )

        if not embedding_guardado:
            continue

        similitud = similitud_coseno(
            embedding_pregunta,
            embedding_guardado
        )

        if similitud > mejor_similitud:

            mejor_similitud = similitud
            mejor_registro = registro


    if (
        mejor_registro
        and mejor_similitud
        >= UMBRAL_SIMILITUD
    ):

        return (
            mejor_registro[
                "respuesta"
            ],
            mejor_similitud,
            mejor_registro[
                "pregunta"
            ]
        )

    return (
        None,
        mejor_similitud,
        None
    )


# =========================================================
# GUARDAR RESPUESTA EN CACHE
# =========================================================

def guardar_en_cache(
    pregunta: str,
    respuesta: str,
    herramientas=None
):

    if not es_consulta_cacheable(
        pregunta
    ):
        return False

    herramientas = (
        herramientas or []
    )

    herramientas_permitidas = {
        "consultar_normativa",
        "consultar_calendario",
    }

    # No guardar acciones personales
    if herramientas:

        if not set(
            herramientas
        ).issubset(
            herramientas_permitidas
        ):
            return False


    datos = cargar_cache()

    pregunta_normalizada = (
        pregunta
        .strip()
        .lower()
    )


    # Evitar duplicados exactos
    for registro in datos:

        if (
            registro.get(
                "pregunta",
                ""
            )
            .strip()
            .lower()
            == pregunta_normalizada
        ):
            return False


    embedding_pregunta = (
        embeddings.embed_query(
            pregunta
        )
    )


    datos.append(
        {
            "pregunta": pregunta,
            "respuesta": respuesta,
            "herramientas": herramientas,
            "embedding": embedding_pregunta
        }
    )


    guardar_cache(
        datos
    )

    return True