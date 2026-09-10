from langchain_community.document_loaders import PyPDFLoader

# Rutas de los archivos
ruta_reglamento = "data/pdf/NUEVO-REGLAMENTO-ACADEMICO_20260525.pdf"
ruta_calendario = "data/pdf/Calendario-Académico-Base-2026_v7.pdf"

# Cargar Reglamento Académico
loader_reglamento = PyPDFLoader(ruta_reglamento)
reglamento = loader_reglamento.load()

# Cargar Calendario Académico
loader_calendario = PyPDFLoader(ruta_calendario)
calendario = loader_calendario.load()

# Unir todos los documentos
documentos = reglamento + calendario

print("Páginas del Reglamento:", len(reglamento))
print("Páginas del Calendario:", len(calendario))
print("Total de páginas cargadas:", len(documentos))

print("\n--- EJEMPLO REGLAMENTO ---\n")
print(reglamento[0].page_content[:1000])

print("\n--- EJEMPLO CALENDARIO ---\n")
print(calendario[0].page_content[:1000])

print("\n--- METADATOS REGLAMENTO ---")
print(reglamento[0].metadata)

print("\n--- METADATOS CALENDARIO ---")
print(calendario[0].metadata)