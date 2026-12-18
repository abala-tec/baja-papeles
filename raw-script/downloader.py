#!/usr/bin/env python3
"""Arrastra un archivo de texto sobre este script: cada línea no vacía se envía con submit_request.py
usando el Python del entorno virtual .venv que está junto a este archivo.

Uso manual: python downloader.py peticiones.txt
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

URL = "https://sci-hub.mx/"  # URL de la página con el formulario (textarea id="request")

HERE = Path(__file__).resolve().parent
VENV_PYTHON = HERE / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def main() -> int:
    if not URL:
        print("ERROR: define URL al principio de downloader.py.")
        return 1
    if len(sys.argv) != 2:
        print("ERROR: arrastra un archivo de texto con las peticiones sobre el script.")
        return 1
    if not VENV_PYTHON.exists():
        print(f"ERROR: no se encontró el entorno virtual en {VENV_PYTHON}")
        return 1

    input_file = Path(sys.argv[1])
    lines = [l.strip() for l in input_file.read_text(encoding="utf-8").splitlines()]
    requests = [l for l in lines if l]
    failed = []
    for i, req in enumerate(requests, 1):
        print(f"\n[{i}/{len(requests)}] {req}", flush=True)
        # cwd=HERE: los PDF y debug_final.png quedan junto a los scripts
        if subprocess.run([str(VENV_PYTHON), str(HERE / "submit_request.py"), URL, req], cwd=HERE).returncode:
            failed.append(req)
        else:
            # Se reescribe tras cada éxito para que un Ctrl+C no pierda el progreso
            input_file.write_text("\n".join(failed + requests[i:]), encoding="utf-8")

    print(f"\nTerminado: {len(requests) - len(failed)} bien, {len(failed)} con error.")
    for req in failed:
        print(f"  - {req}")
    return 1 if failed else 0


if __name__ == "__main__":
    # Al soltar un archivo en Thunar el script corre sin terminal: se reabre en una para ver los mensajes
    terminal = shutil.which("xfce4-terminal")
    if not sys.stdout.isatty() and terminal and "DOWNLOADER_IN_TERMINAL" not in os.environ:
        os.environ["DOWNLOADER_IN_TERMINAL"] = "1"
        os.execv(terminal, [terminal, "--hold", "-x", sys.executable, __file__, *sys.argv[1:]])
    sys.exit(main())
