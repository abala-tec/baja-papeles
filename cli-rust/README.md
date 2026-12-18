# paper-download (Rust)

Versión en Rust de [`cli/paper_downloader.py`](../cli/paper_downloader.py): mismos argumentos, misma salida y mismos códigos de salida. Compila a **un solo ejecutable** sin Python, venv ni chromedriver, así que puedes copiarlo a cualquier proyecto o a tu `PATH`.

Solo requiere tener **Google Chrome o Chromium** instalado. Si no lo encuentra, indica la ruta con la variable de entorno `CHROME=/ruta/a/chrome`.

## Compilar

1. Instala Rust (una sola vez):
   - **Linux / macOS**: `curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh` y abre una terminal nueva.
   - **Windows**: descarga y ejecuta `rustup-init.exe` desde https://rustup.rs (pide instalar las Build Tools de Visual Studio).
2. Compila en modo release:
   ```sh
   cd ruta/a/cli-rust
   cargo build --release
   ```
3. El ejecutable queda en:
   - Linux / macOS: `target/release/paper-download`
   - Windows: `target\release\paper-download.exe`

La URL del sitio está en la constante `URL` de `src/main.rs`; si la cambias, vuelve a compilar.

## Instalar o copiar a otro proyecto

El ejecutable no depende de esta carpeta: puedes moverlo o copiarlo donde quieras.

**Para usarlo en todos tus proyectos** (ponerlo en el `PATH`):
```sh
cp target/release/paper-download ~/.local/bin/          # Linux; ~/.local/bin debe estar en el PATH
```
```powershell
# Windows: copia el .exe a una carpeta que esté en el PATH, p. ej.
mkdir $HOME\bin -Force; copy target\release\paper-download.exe $HOME\bin\
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$HOME\bin", "User")
```

**Para un proyecto concreto**, cópialo dentro de él y llámalo con su ruta:
```sh
mkdir -p otro-proyecto/tools
cp target/release/paper-download otro-proyecto/tools/
cd otro-proyecto && ./tools/paper-download 10.3390/s25185918 -o papers/
```

El binario se compila para el sistema donde corres `cargo build`: uno de Linux no corre en Windows ni al revés. Para cada sistema, compílalo ahí.

## Uso

Idéntico a la versión en Python:

```sh
paper-download 10.3390/s25185918 10.1000/xyz -o papers/
paper-download -f dois.txt -o papers/     # el archivo se reescribe y quedan solo las pendientes y las fallidas
cat dois.txt | paper-download -o papers/
paper-download --help
```

- **stdout**: una línea por PDF descargado, `<petición>\t<ruta absoluta>`.
- **stderr**: progreso y errores. Cada fallo deja una captura `debug_<n>.png` en la carpeta de salida.
- **Código de salida**: `0` si todo salió bien, `1` si falló al menos una petición y `2` si el uso es incorrecto.

Para que una IA lo use desde otro proyecto, pega en su `AGENTS.md`, `CLAUDE.md` o `GEMINI.md` el mismo bloque que indica [`cli/README.md`](../cli/README.md#para-usarlo-desde-otro-proyecto-con-una-ia) (si lo copiaste a `tools/`, usa `./tools/paper-download`).
