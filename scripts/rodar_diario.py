"""Rotina diária do Agendador de Tarefas: carrega as cotações e roda o dbt.

Grava o resultado em logs/atualizacao.log e termina com código 1 se algo falhar.
"""

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
LOG = RAIZ / "logs" / "atualizacao.log"
TAMANHO_MAXIMO = 1_000_000
BIN = Path(sys.executable).parent


def main():
    load_dotenv(RAIZ / "scripts" / ".env")
    chave = RAIZ / os.environ["GOOGLE_APPLICATION_CREDENTIALS"]
    ambiente = {
        **os.environ,
        "GOOGLE_APPLICATION_CREDENTIALS": str(chave),
        "PYTHONUTF8": "1",
        "PYTHONUNBUFFERED": "1",
    }
    etapas = [
        ("cotações", [BIN / "python.exe", RAIZ / "scripts" / "atualizar_cotacoes.py"], RAIZ),
        (
            "dbt",
            [BIN / "dbt.exe", "--no-use-colors", "build", "--profiles-dir", "ci"],
            RAIZ / "finance_analytics",
        ),
    ]

    LOG.parent.mkdir(exist_ok=True)
    if LOG.exists() and LOG.stat().st_size > TAMANHO_MAXIMO:
        LOG.replace(LOG.with_suffix(".anterior.log"))

    with LOG.open("a", encoding="utf-8") as log:

        def anotar(texto):
            print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {texto}", file=log, flush=True)

        anotar("início")
        for nome, comando, pasta in etapas:
            try:
                codigo = subprocess.run(
                    comando,
                    cwd=pasta,
                    env=ambiente,
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=900,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                ).returncode
            except (OSError, subprocess.TimeoutExpired) as erro:
                anotar(f"FALHA em {nome}: {erro}")
                return 1
            if codigo:
                anotar(f"FALHA em {nome} (código {codigo})")
                return 1
        anotar("concluído")
    return 0


if __name__ == "__main__":
    sys.exit(main())
