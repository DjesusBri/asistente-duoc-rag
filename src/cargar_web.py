from bs4 import SoupStrainer
from langchain_community.document_loaders import WebBaseLoader

# Leer URLs
with open("data/web/urls.txt", "r", encoding="utf-8") as archivo:
    urls = [
        linea.strip()
        for linea in archivo
        if linea.strip()
    ]

print("URLs encontradas:", len(urls))

# Intentar extraer solo título y cuerpo del artículo
filtro = SoupStrainer(
    class_=("article-title", "article-body")
)

loader = WebBaseLoader(
    web_paths=urls,
    bs_kwargs={
        "parse_only": filtro
    }
)

documentos_web = loader.load()

print("Documentos cargados:", len(documentos_web))

for i, doc in enumerate(documentos_web, start=1):

    print("\n" + "=" * 80)
    print(f"DOCUMENTO {i}")

    print("Fuente:", doc.metadata.get("source"))
    print("Título:", doc.metadata.get("title"))

    print("\nCONTENIDO LIMPIO:\n")
    print(doc.page_content[:2500])