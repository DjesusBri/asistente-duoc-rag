from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Rutas
ruta_reglamento = "data/pdf/NUEVO-REGLAMENTO-ACADEMICO_20260525.pdf"
ruta_calendario = "data/pdf/Calendario-Académico-Base-2026_v7.pdf"

# Cargar documentos
reglamento = PyPDFLoader(ruta_reglamento).load()
calendario = PyPDFLoader(ruta_calendario).load()

documentos = reglamento + calendario

# Crear divisor de texto
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=150
)

# Dividir en chunks
chunks = text_splitter.split_documents(documentos)

print("Total de páginas originales:", len(documentos))
print("Total de chunks generados:", len(chunks))

print("\n--- PRIMER CHUNK ---\n")
print(chunks[0].page_content)

print("\n--- METADATOS DEL PRIMER CHUNK ---\n")
print(chunks[0].metadata)

print("\n--- CHUNK DE EJEMPLO ---\n")
print(chunks[10].page_content)

print("\n--- METADATOS CHUNK 10 ---\n")
print(chunks[10].metadata)