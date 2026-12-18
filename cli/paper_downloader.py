"""paper-download: descarga PDFs de papers a partir de DOIs o peticiones de texto.

Para cada petición abre URL en Chrome headless, la escribe en <textarea id="request">, envía el formulario
y descarga el PDF del <object type="application/pdf"> (o del enlace "here") de la página de respuesta.
"""
import argparse
import os
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

URL = "https://sci-hub.mx"  # URL de la página con el formulario (textarea id="request")

EPILOG = """\
ejemplos:
  paper-download 10.3390/s25185918 -o papers/
  paper-download -f dois.txt -o papers/
  cat dois.txt | paper-download -o papers/

salida:
  stdout  una línea por PDF descargado: <petición><TAB><ruta absoluta del pdf>
  stderr  progreso y errores (con la ruta de la captura debug_<n>.png de cada fallo)
  código  0 = todo bien, 1 = falló al menos una petición, 2 = uso incorrecto
"""


class DownloadError(Exception):
    pass


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def download_pdf(pdf_url: str, out_dir: Path) -> Path:
    path = urlparse(pdf_url).path
    filename = os.path.basename(path) or "documento.pdf"
    if not filename.lower().endswith(".pdf"):
        # p. ej. "/1424-8220/25/18/5918/pdf" -> "1424-8220_25_18_5918_pdf.pdf" (con solo "pdf" se sobrescribirían)
        filename = path.strip("/").replace("/", "_") + ".pdf"
    dest = (out_dir / filename).resolve()
    # User-Agent de navegador: algunos servidores rechazan el de urllib
    req = urllib.request.Request(pdf_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    dest.write_bytes(data)
    return dest


def submit(driver, text: str, out_dir: Path) -> Path:
    driver.get(URL)
    wait = WebDriverWait(driver, 15)
    try:
        textarea = wait.until(EC.presence_of_element_located((By.ID, "request")))
        textarea.clear()
        textarea.send_keys(text)
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, '[type="submit"]'))).click()
        wait.until(EC.staleness_of(textarea))  # espera a que cargue la página resultante
    except TimeoutException:
        raise DownloadError("No se pudo enviar el formulario (textarea id=\"request\" o botón submit).")

    # Una sola espera para ambos: el object PDF o, si no hay, el enlace <a target="blank" translate="en:here">here</a>
    # (se busca por target, translate y texto porque el href cambia de un sitio a otro)
    link_xpath = '//a[@target="blank" and @translate="en:here" and normalize-space()="here"]'
    try:
        wait.until(EC.presence_of_element_located((By.XPATH, f'//object[@type="application/pdf"] | {link_xpath}')))
    except TimeoutException:
        raise DownloadError('No se encontró ni el object type="application/pdf" ni el enlace "here".')

    objs = driver.find_elements(By.CSS_SELECTOR, 'object[type="application/pdf"]')
    if objs:
        data = objs[0].get_attribute("data")
    else:
        data = driver.find_element(By.XPATH, link_xpath).get_attribute("href")
    if not data:
        raise DownloadError("No se encontró la ruta del PDF (atributo data/href vacío).")

    # urljoin antepone la URL de la página respetando rutas relativas, "/..." y "//dominio/..."
    pdf_url = urldefrag(urljoin(driver.current_url, data)).url
    try:
        return download_pdf(pdf_url, out_dir)
    except Exception as e:
        raise DownloadError(f"No se pudo bajar el PDF desde {pdf_url}: {e}")


def read_requests(args) -> list[str]:
    if args.requests:
        lines = args.requests
    elif args.file:
        lines = args.file.read_text(encoding="utf-8").splitlines()
    elif not sys.stdin.isatty():
        lines = sys.stdin.read().splitlines()
    else:
        lines = []
    return [l.strip() for l in lines if l.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="paper-download",
        description="Descarga PDFs de papers a partir de DOIs (o cualquier petición de texto).",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("requests", nargs="*", metavar="PETICIÓN", help="DOI o texto a pedir")
    parser.add_argument("-f", "--file", type=Path, help="archivo con una petición por línea; "
                        "se reescribe tras cada éxito dejando solo las pendientes y las fallidas")
    parser.add_argument("-o", "--out", type=Path, default=Path.cwd(), help="carpeta de salida (por defecto: la actual)")
    args = parser.parse_args(argv)

    if args.requests and args.file:
        parser.error("usa peticiones como argumentos o -f, no ambos")
    if args.file and not args.file.is_file():
        parser.error(f"no existe el archivo {args.file}")
    requests = read_requests(args)
    if not requests:
        parser.error("no hay peticiones: pásalas como argumentos, con -f o por stdin")

    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    try:
        driver = webdriver.Chrome(options=options)
    except WebDriverException as e:
        log(f"ERROR: no se pudo iniciar Chrome: {e.msg}")
        return 1

    failed = []
    try:
        for i, req in enumerate(requests, 1):
            log(f"[{i}/{len(requests)}] {req}")
            try:
                pdf = submit(driver, req, out_dir)
            except (DownloadError, WebDriverException) as e:
                shot = out_dir / f"debug_{i}.png"
                driver.save_screenshot(str(shot))
                msg = e.msg if isinstance(e, WebDriverException) else e  # sin el stacktrace de chromedriver
                log(f"  ERROR: {msg}\n  captura: {shot}")
                failed.append(req)
                continue
            print(f"{req}\t{pdf}", flush=True)
            if args.file:
                # Se reescribe tras cada éxito para que un Ctrl+C no pierda el progreso
                args.file.write_text("\n".join(failed + requests[i:]), encoding="utf-8")
    finally:
        driver.quit()

    log(f"Terminado: {len(requests) - len(failed)} bien, {len(failed)} con error.")
    for req in failed:
        log(f"  - {req}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
