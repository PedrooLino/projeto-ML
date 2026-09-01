import requests
from bs4 import BeautifulSoup
import json
import csv
import re
import time

BASE_URL = "https://www.zapimoveis.com.br/venda/apartamentos/pr+cascavel/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9",
}

# Quantas páginas você quer pegar (cada página tem ~30 anúncios)
MAX_PAGINAS = 5  # ajuste aqui - o site tinha ~1434 anúncios / 30 = ~48 páginas no total


def extrair_bairro(titulo: str):
    """Extrai o bairro do título. Retorna None se o título não tiver essa info
    (alguns anúncios do próprio site vêm sem bairro no título)."""
    match = re.search(r"\bem\s+([^,]+),\s*Cascavel", titulo)
    if match:
        return match.group(1).strip()
    return None  # título termina em "em" sem nada depois, ou outro formato


def extrair_apartamentos_da_pagina(pagina: int):
    url = BASE_URL if pagina == 1 else f"{BASE_URL}?pagina={pagina}"
    print(f"Buscando página {pagina}: {url}")

    response = requests.get(url, headers=HEADERS)
    if response.status_code != 200:
        print(f"  -> Status {response.status_code}, pulando essa página")
        return []

    soup = BeautifulSoup(response.text, "html.parser")

    dados_lista = None
    for s in soup.find_all("script"):
        if s.string and '"@type":"ItemList"' in s.string:
            dados_lista = json.loads(s.string)
            break

    if not dados_lista:
        print("  -> Não achou ItemList nessa página")
        return []

    apartamentos = []
    for item in dados_lista["itemListElement"]:
        p = item["item"]
        endereco = p.get("address", {})
        oferta = p.get("offers", {})
        area = p.get("floorSize", {})
        titulo = p.get("name", "")

        cond_prop = oferta.get("additionalProperty")
        condominio = None
        if isinstance(cond_prop, dict):
            condominio = cond_prop.get("value")
        elif isinstance(cond_prop, list):
            for prop in cond_prop:
                if prop.get("name") == "Condominium Fee":
                    condominio = prop.get("value")

        apto = {
            "id": p.get("@id"),
            "titulo": titulo,
            "preco": oferta.get("price"),
            "condominio": condominio,
            "rua": endereco.get("streetAddress"),
            "bairro": extrair_bairro(titulo),
            "cidade": endereco.get("addressLocality"),
            "quartos": p.get("numberOfBedrooms"),
            "banheiros": p.get("numberOfBathroomsTotal"),
            "area_m2": area.get("value"),
            "url": p.get("url"),
        }
        apartamentos.append(apto)

    print(f"  -> {len(apartamentos)} anúncios encontrados")
    return apartamentos


# --- Loop de paginação ---
todos_apartamentos = []
ids_vistos = set()

for pagina in range(1, MAX_PAGINAS + 1):
    itens_pagina = extrair_apartamentos_da_pagina(pagina)

    if not itens_pagina:
        print("Página vazia, parando por aqui.")
        break

    novos = 0
    for apto in itens_pagina:
        if apto["id"] not in ids_vistos:
            ids_vistos.add(apto["id"])
            todos_apartamentos.append(apto)
            novos += 1

    if novos == 0:
        print("Nenhum anúncio novo nessa página (provavelmente chegou ao fim), parando.")
        break

    time.sleep(2)  # pausa entre requisições para não sobrecarregar o servidor

# --- Resultado final ---
sem_bairro = sum(1 for a in todos_apartamentos if a["bairro"] is None)
print(f"\nTotal de apartamentos únicos coletados: {len(todos_apartamentos)}")
print(f"Anúncios sem bairro identificável no título: {sem_bairro}")

if todos_apartamentos:
    colunas = todos_apartamentos[0].keys()
    with open("apartamentos_cascavel.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=colunas)
        writer.writeheader()
        writer.writerows(todos_apartamentos)
    print(f"✅ Salvo em apartamentos_cascavel.csv")
