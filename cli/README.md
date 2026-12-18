# paper-download

CLI para bajar PDFs de papers desde cualquier proyecto. Lo puede usar cualquier IA o harness que corra comandos de shell, como Claude Code, Codex, Gemini CLI, Aider o Cursor.

## Instalación

Requiere Python 3.10 o más nuevo y Google Chrome. Deja esta carpeta en un lugar fijo: si la mueves, el comando deja de funcionar.

**Linux**
```sh
cd ruta/a/cli
python3 -m venv .venv
.venv/bin/pip install -e .
ln -sf "$PWD/.venv/bin/paper-download" ~/.local/bin/paper-download   # ~/.local/bin debe estar en el PATH
```

**Windows (PowerShell)**
```powershell
cd ruta\a\cli
py -m venv .venv
.venv\Scripts\pip install -e .
# Agrega .venv\Scripts al PATH de usuario y abre una terminal nueva:
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$PWD\.venv\Scripts", "User")
```

El comando funciona desde cualquier proyecto, aunque ese proyecto tenga su propio venv activado: el ejecutable siempre usa el Python de `cli/.venv`. Con `-e`, los cambios al código se aplican sin reinstalar.

## Uso

```sh
paper-download 10.3390/s25185918 10.1000/xyz -o papers/
paper-download -f dois.txt -o papers/     # el archivo se reescribe y quedan solo las pendientes y las fallidas
cat dois.txt | paper-download -o papers/
```

- **stdout**: una línea por PDF descargado, `<petición>\t<ruta absoluta>`.
- **stderr**: progreso y errores. Cada fallo deja una captura `debug_<n>.png` en la carpeta de salida.
- **Código de salida**: `0` si todo salió bien, `1` si falló al menos una petición y `2` si el uso es incorrecto.

## Para usarlo desde otro proyecto con una IA

Pega esto en el `AGENTS.md`, `CLAUDE.md` o `GEMINI.md` del proyecto:

```markdown
## Descargar papers
Para bajar PDFs de papers usa `paper-download <DOI...> -o papers/` (ver `paper-download --help`).
Imprime `petición<TAB>ruta` por cada PDF descargado; si alguno falla sale con código 1 y el detalle está en stderr.
```
