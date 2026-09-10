from bs4 import SoupStrainer
from langchain_community.document_loaders import PyPDFLoader, WebBaseLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

# -------------------------
# 1. CARGAR PDF
# -------------------------

ruta_reglamento = "data/pdf/NUEVO-REGLAMENTO-ACADEMICO_20260525.pdf"
ruta_calendario = "data/pdf/Calendario-Académico-Base-2026_v7.pdf"

reglamento = PyPDFLoader(ruta_reglamento).load()
calendario = PyPDFLoader(ruta_calendario).load()

documentos_pdf = reglamento + calendario

print("Documentos PDF cargados:", len(documentos_pdf))

# -------------------------
# 2. CARGAR WEB
# -------------------------

with open("data/web/urls.txt", "r", encoding="utf-8") as archivo:
    urls = [
        linea.strip()
        for linea in archivo
        if linea.strip()
    ]

filtro = SoupStrainer(
    class_=("article-title", "article-body")
)

loader_web = WebBaseLoader(
    web_paths=urls,
    bs_kwargs={
        "parse_only": filtro
    }
)

documentos_web = loader_web.load()

print("Documentos Web cargados:", len(documentos_web))

# Agregar tipo de fuente como metadato
for doc in documentos_pdf:
    doc.metadata["tipo_fuente"] = "PDF"

for doc in documentos_web:
    doc.metadata["tipo_fuente"] = "WEB"

# -------------------------
# 3. UNIR FUENTES
# -------------------------

documentos = documentos_pdf + documentos_web

print("Total de documentos:", len(documentos))

# -------------------------
# 4. CHUNKING
# -------------------------

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=700,
    chunk_overlap=100,
    separators=[
        "\nArtículo N°",
        "\nTÍTULO",
        "\n\n",
        "\n",
        ". ",
        " "
    ],
    keep_separator=True
)

chunks = text_splitter.split_documents(documentos)

print("Total de chunks V3:", len(chunks))

# -------------------------
# 5. EMBEDDINGS
# -------------------------

embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

# -------------------------
# 6. CREAR FAISS
# -------------------------

vectorstore = FAISS.from_documents(
    chunks,
    embeddings
)

vectorstore.save_local("vectorstore_duoc")

print("Vector Store V3 creado correctamente.")