"""Atualização diária das cotações (AwesomeAPI -> BigQuery).

Pode rodar quantas vezes for preciso: cada dia fica com uma única cotação por
moeda, a mais recente. O nível gratuito do BigQuery não aceita UPDATE nem MERGE,
então o histórico é unido em memória e a tabela é recriada em uma única operação:
se algo falhar, os dados anteriores continuam lá.
"""

import os
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from google.api_core.exceptions import NotFound
from google.cloud import bigquery

MOEDAS = ("USD", "EUR", "BTC")
DATASET = "raw_data"
DIAS_API = 30
FUSO = ZoneInfo("America/Sao_Paulo")

COLUNAS = {"timestamp": "STRING", "moeda": "STRING", "bid": "FLOAT64", "ask": "FLOAT64"}


def buscar_api(moeda, tentativas=5):
    url = f"https://economia.awesomeapi.com.br/json/daily/{moeda}-BRL/{DIAS_API}"
    # Sem chave, a API limita acessos por IP, e os do GitHub são compartilhados.
    chave = os.getenv("AWESOMEAPI_KEY")
    cabecalhos = {"x-api-key": chave} if chave else {}
    for tentativa in range(1, tentativas + 1):
        try:
            resposta = requests.get(url, headers=cabecalhos, timeout=20)
            resposta.raise_for_status()
            dados = resposta.json()
            break
        except (requests.RequestException, ValueError) as erro:
            if tentativa == tentativas:
                raise
            espera = 5 * 2 ** (tentativa - 1)
            print(f"  tentativa {tentativa} falhou ({erro}); nova tentativa em {espera}s")
            time.sleep(espera)

    registros = [
        {
            "timestamp": datetime.fromtimestamp(int(d["timestamp"]), FUSO)
            .replace(tzinfo=None)
            .isoformat(),
            "moeda": moeda,
            "bid": float(d["bid"]),
            "ask": float(d["ask"]),
        }
        for d in dados
    ]
    if not registros:
        raise RuntimeError(f"A API não devolveu cotações de {moeda}.")
    return registros


def ler_existentes(cliente, tabela):
    try:
        linhas = cliente.list_rows(cliente.get_table(tabela))
    except NotFound:
        return []
    return [{coluna: linha[coluna] for coluna in COLUNAS} for linha in linhas]


def uma_por_dia(registros):
    """Mantém só a cotação mais recente de cada dia."""
    por_dia = {}
    for registro in registros:
        dia = registro["timestamp"][:10]
        if dia not in por_dia or registro["timestamp"] >= por_dia[dia]["timestamp"]:
            por_dia[dia] = registro
    return [por_dia[dia] for dia in sorted(por_dia)]


def recriar_tabela(cliente, tabela, registros):
    """Substitui a tabela inteira, com data de criação nova.

    No nível gratuito, o prazo de 60 dias da tabela é limitado pela data de
    criação e não pode ser renovado. Recriar a tabela todo dia reinicia o prazo.
    """
    colunas = ", ".join(f"`{nome}` {tipo} NOT NULL" for nome, tipo in COLUNAS.items())
    linhas = [
        bigquery.StructQueryParameter(
            None,
            *(
                bigquery.ScalarQueryParameter(nome, tipo, registro[nome])
                for nome, tipo in COLUNAS.items()
            ),
        )
        for registro in registros
    ]
    cliente.query_and_wait(
        f"CREATE OR REPLACE TABLE `{tabela}` ({colunas}) AS SELECT * FROM UNNEST(@linhas)",
        job_config=bigquery.QueryJobConfig(
            query_parameters=[bigquery.ArrayQueryParameter("linhas", "STRUCT", linhas)]
        ),
    )


def atualizar(cliente, moeda):
    tabela = f"{cliente.project}.{DATASET}.raw_{moeda.lower()}brl"
    existentes = ler_existentes(cliente, tabela)
    finais = uma_por_dia(existentes + buscar_api(moeda))

    recriar_tabela(cliente, tabela, finais)

    ultimo = finais[-1]
    print(
        f"{moeda}: {len(existentes)} -> {len(finais)} dias, "
        f"último {ultimo['timestamp']} a R$ {ultimo['bid']}"
    )


def main():
    if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        from dotenv import load_dotenv  # só no computador; no GitHub vem do segredo

        raiz = Path(__file__).resolve().parent.parent
        load_dotenv(raiz / "scripts" / ".env")
        os.chdir(raiz)

    cliente = bigquery.Client(project=os.environ["GCP_PROJECT_ID"])
    for moeda in MOEDAS:
        atualizar(cliente, moeda)


if __name__ == "__main__":
    sys.exit(main())
