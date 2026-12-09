"""Abre una URL en Chrome headless, escribe texto en <textarea id="request">, hace click en el botón
type="submit" y descarga el PDF del <object type="application/pdf"> de la página de respuesta.

Uso: python submit_request.py <url> <texto>
"""
import os
import sys
import urllib.request
from urllib.parse import urldefrag, urljoin, urlparse

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


def error(msg: str):
    sys.exit(f"ERROR: {msg}")


def download_pdf(pdf_url: str) -> str:
    filename = os.path.basename(urlparse(pdf_url).path) or "documento.pdf"
    # User-Agent de navegador: algunos servidores rechazan el de urllib
    req = urllib.request.Request(pdf_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(filename, "wb") as f:
        f.write(resp.read())
    return filename


def submit(url: str, text: str) -> str:
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    driver = webdriver.Chrome(options=options)
    try:
        driver.get(url)
        wait = WebDriverWait(driver, 15)
        textarea = wait.until(EC.presence_of_element_located((By.ID, "request")))
        textarea.clear()
        textarea.send_keys(text)
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, '[type="submit"]'))).click()
        wait.until(EC.staleness_of(textarea))  # espera a que cargue la página resultante

        try:
            obj = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'object[type="application/pdf"]')))
        except TimeoutException:
            error('No se encontró el object type="application/pdf".')

        data = obj.get_attribute("data")
        if not data:
            error("No se encontró la ruta del PDF (atributo data vacío).")

        # urljoin antepone la URL de la página respetando rutas relativas, "/..." y "//dominio/..."
        pdf_url = urldefrag(urljoin(driver.current_url, data)).url
        try:
            return download_pdf(pdf_url)
        except Exception as e:
            error(f"No se pudo bajar el PDF desde {pdf_url}: {e}")
    finally:
        driver.save_screenshot("debug_final.png")  # también se guarda si algo falló
        driver.quit()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Uso: python submit_request.py <url> <texto>")
    print(f"PDF guardado en: {submit(sys.argv[1], sys.argv[2])}")
