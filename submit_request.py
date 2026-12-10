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
    path = urlparse(pdf_url).path
    filename = os.path.basename(path) or "documento.pdf"
    if not filename.lower().endswith(".pdf"):
        # p. ej. "/1424-8220/25/18/5918/pdf" -> "1424-8220_25_18_5918_pdf.pdf" (con solo "pdf" se sobrescribirían)
        filename = path.strip("/").replace("/", "_") + ".pdf"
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

        # Una sola espera para ambos: el object PDF o, si no hay, el enlace <a target="blank" translate="en:here">here</a>
        # (se busca por target, translate y texto porque el href cambia de un sitio a otro)
        link_xpath = '//a[@target="blank" and @translate="en:here" and normalize-space()="here"]'
        try:
            wait.until(EC.presence_of_element_located((By.XPATH, f'//object[@type="application/pdf"] | {link_xpath}')))
        except TimeoutException:
            error('No se encontró ni el object type="application/pdf" ni el enlace "here".')

        objs = driver.find_elements(By.CSS_SELECTOR, 'object[type="application/pdf"]')
        if objs:
            data = objs[0].get_attribute("data")
        else:
            data = driver.find_element(By.XPATH, link_xpath).get_attribute("href")
        if not data:
            error("No se encontró la ruta del PDF (atributo data/href vacío).")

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
