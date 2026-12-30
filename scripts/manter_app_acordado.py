"""Visita o painel no Streamlit Community Cloud para ele não dormir.

Abre o app no Chrome, clica no botão de acordar se ele estiver dormindo e só
termina com sucesso quando o título do painel aparece na tela.

Uso: python scripts/manter_app_acordado.py
"""

import os
import sys
import time

from playwright.sync_api import Error, sync_playwright

URL = os.getenv("APP_URL", "https://ls-pipeline-financeiro-realtime.streamlit.app/")
LIMITE_SEGUNDOS = int(os.getenv("LIMITE_SEGUNDOS", "300"))
SELETOR_PAINEL = ".hero-title"
TEXTO_BOTAO = "get this app back up"
PERMANENCIA_MS = 10_000


def painel_visivel(page) -> bool:
    # O Streamlit Cloud mostra o app dentro de um iframe.
    for frame in page.frames:
        try:
            if frame.locator(SELETOR_PAINEL).first.is_visible():
                return True
        except Error:
            continue  # o iframe foi recarregado durante a verificação
    return False


def visitar(page) -> bool:
    page.goto(URL, wait_until="domcontentloaded", timeout=60_000)
    botao = page.get_by_role("button", name=TEXTO_BOTAO)
    clicou = False
    fim = time.monotonic() + LIMITE_SEGUNDOS

    while time.monotonic() < fim:
        if painel_visivel(page):
            page.wait_for_timeout(PERMANENCIA_MS)
            print("O app estava dormindo e acordou." if clicou else "O app já estava no ar.")
            return True
        if not clicou and botao.count() and botao.first.is_visible():
            print("App dormindo. Clicando no botão para acordar...")
            botao.first.click()
            clicou = True
        page.wait_for_timeout(2_000)
    return False


def main() -> int:
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel="chrome")
        try:
            if visitar(navegador.new_page()):
                return 0
        finally:
            navegador.close()
    print(f"O painel não apareceu em {LIMITE_SEGUNDOS} segundos: {URL}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
