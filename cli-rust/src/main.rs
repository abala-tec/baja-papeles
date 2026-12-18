//! paper-download: descarga PDFs de papers a partir de DOIs o peticiones de texto.
//!
//! Versión en Rust de `cli/paper_downloader.py`. Para cada petición abre URL en Chrome headless,
//! la escribe en <textarea id="request">, envía el formulario y descarga el PDF del
//! <object type="application/pdf"> (o del enlace "here") de la página de respuesta.

use std::ffi::OsStr;
use std::io::{IsTerminal, Read, Write};
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::time::Duration;

use anyhow::{anyhow, Context, Result};
use clap::{error::ErrorKind, CommandFactory, Parser};
use headless_chrome::protocol::cdp::Page::CaptureScreenshotFormatOption;
use headless_chrome::{Browser, LaunchOptions, Tab};
use url::Url;

const URL: &str = "https://sci-hub.mx"; // URL de la página con el formulario (textarea id="request")

const EPILOG: &str = "\
ejemplos:
  paper-download 10.3390/s25185918 -o papers/
  paper-download -f dois.txt -o papers/
  cat dois.txt | paper-download -o papers/

salida:
  stdout  una línea por PDF descargado: <petición><TAB><ruta absoluta del pdf>
  stderr  progreso y errores (con la ruta de la captura debug_<n>.png de cada fallo)
  código  0 = todo bien, 1 = falló al menos una petición, 2 = uso incorrecto";

// Enlace <a target="blank" translate="en:here">here</a>: se busca por target, translate y texto
// porque el href cambia de un sitio a otro.
const LINK_XPATH: &str = r#"//a[@target="blank" and @translate="en:here" and normalize-space()="here"]"#;
const PDF_OBJECT: &str = r#"object[type="application/pdf"]"#;

#[derive(Parser)]
#[command(
    name = "paper-download",
    about = "Descarga PDFs de papers a partir de DOIs (o cualquier petición de texto).",
    after_help = EPILOG
)]
struct Cli {
    /// DOI o texto a pedir
    #[arg(value_name = "PETICIÓN")]
    requests: Vec<String>,

    /// Archivo con una petición por línea; se reescribe tras cada éxito dejando solo las pendientes y las fallidas
    #[arg(short, long)]
    file: Option<PathBuf>,

    /// Carpeta de salida (por defecto: la actual)
    #[arg(short, long, default_value = ".")]
    out: PathBuf,
}

macro_rules! log {
    ($($arg:tt)*) => { eprintln!($($arg)*) };
}

fn usage_error(msg: &str) -> ! {
    Cli::command().error(ErrorKind::ValueValidation, msg).exit()
}

fn download_pdf(pdf_url: &Url, out_dir: &Path) -> Result<PathBuf> {
    let path = pdf_url.path();
    let base = path.rsplit('/').next().unwrap_or("");
    let filename = if base.is_empty() {
        "documento.pdf".to_string()
    } else if !base.to_lowercase().ends_with(".pdf") {
        // p. ej. "/1424-8220/25/18/5918/pdf" -> "1424-8220_25_18_5918_pdf.pdf" (con solo "pdf" se sobrescribirían)
        format!("{}.pdf", path.trim_matches('/').replace('/', "_"))
    } else {
        base.to_string()
    };
    let dest = out_dir.join(filename);
    // User-Agent de navegador: algunos servidores rechazan el de las librerías HTTP
    let resp = ureq::get(pdf_url.as_str())
        .set("User-Agent", "Mozilla/5.0")
        .timeout(Duration::from_secs(60))
        .call()?;
    let mut data = Vec::new();
    resp.into_reader().read_to_end(&mut data)?;
    std::fs::write(&dest, data)?;
    Ok(dest)
}

fn submit(tab: &Tab, text: &str, out_dir: &Path) -> Result<PathBuf> {
    tab.set_default_timeout(Duration::from_secs(15));
    tab.navigate_to(URL)?.wait_until_navigated()?;
    (|| -> Result<()> {
        let textarea = tab.wait_for_element("#request")?;
        textarea.call_js_fn("function() { this.value = ''; }", vec![], false)?;
        textarea.click()?;
        tab.type_str(text)?;
        tab.wait_for_element(r#"[type="submit"]"#)?.click()?;
        Ok(())
    })()
    .map_err(|_| anyhow!("No se pudo enviar el formulario (textarea id=\"request\" o botón submit)."))?;

    // Una sola espera para ambos: el object PDF o, si no hay, el enlace "here".
    // Incluye la carga de la página resultante (en la página del formulario no existen).
    tab.set_default_timeout(Duration::from_secs(30));
    tab.wait_for_xpath(&format!(r#"//object[@type="application/pdf"] | {LINK_XPATH}"#))
        .map_err(|_| anyhow!(r#"No se encontró ni el object type="application/pdf" ni el enlace "here"."#))?;

    let data = match tab.find_element(PDF_OBJECT) {
        Ok(obj) => obj.get_attribute_value("data")?,
        Err(_) => tab.find_element_by_xpath(LINK_XPATH)?.get_attribute_value("href")?,
    }
    .filter(|d| !d.is_empty())
    .ok_or_else(|| anyhow!("No se encontró la ruta del PDF (atributo data/href vacío)."))?;

    // join antepone la URL de la página respetando rutas relativas, "/..." y "//dominio/..."
    let mut pdf_url = Url::parse(&tab.get_url())?.join(&data)?;
    pdf_url.set_fragment(None);
    download_pdf(&pdf_url, out_dir).map_err(|e| anyhow!("No se pudo bajar el PDF desde {pdf_url}: {e}"))
}

fn read_requests(cli: &Cli) -> Result<Vec<String>> {
    let text = if !cli.requests.is_empty() {
        cli.requests.join("\n")
    } else if let Some(file) = &cli.file {
        std::fs::read_to_string(file).with_context(|| format!("no se pudo leer {}", file.display()))?
    } else if !std::io::stdin().is_terminal() {
        let mut s = String::new();
        std::io::stdin().read_to_string(&mut s)?;
        s
    } else {
        String::new()
    };
    Ok(text.lines().map(str::trim).filter(|l| !l.is_empty()).map(String::from).collect())
}

fn launch_browser() -> Result<Browser> {
    let options = LaunchOptions::default_builder()
        .headless(false) // se pasa --headless=new abajo, igual que la versión en Python
        .args(vec![OsStr::new("--headless=new")])
        // por defecto el navegador se cierra tras 30 s sin eventos; una descarga lenta puede tardar más
        .idle_browser_timeout(Duration::from_secs(600))
        .build()?;
    Browser::new(options)
}

fn run(cli: Cli) -> Result<u8> {
    if !cli.requests.is_empty() && cli.file.is_some() {
        usage_error("usa peticiones como argumentos o -f, no ambos");
    }
    if let Some(file) = &cli.file {
        if !file.is_file() {
            usage_error(&format!("no existe el archivo {}", file.display()));
        }
    }
    let requests = read_requests(&cli)?;
    if requests.is_empty() {
        usage_error("no hay peticiones: pásalas como argumentos, con -f o por stdin");
    }

    std::fs::create_dir_all(&cli.out)?;
    let out_dir = std::path::absolute(&cli.out)?;

    let browser = match launch_browser() {
        Ok(b) => b,
        Err(e) => {
            log!("ERROR: no se pudo iniciar Chrome: {e}");
            return Ok(1);
        }
    };
    let tab = browser.new_tab()?;

    let mut failed: Vec<String> = Vec::new();
    let total = requests.len();
    for (i, req) in requests.iter().enumerate() {
        let n = i + 1;
        log!("[{n}/{total}] {req}");
        match submit(&tab, req, &out_dir) {
            Ok(pdf) => {
                println!("{req}\t{}", pdf.display());
                std::io::stdout().flush()?;
                if let Some(file) = &cli.file {
                    // Se reescribe tras cada éxito para que un Ctrl+C no pierda el progreso
                    let pending: Vec<&str> = failed.iter().chain(&requests[n..]).map(String::as_str).collect();
                    std::fs::write(file, pending.join("\n"))?;
                }
            }
            Err(e) => {
                let shot = out_dir.join(format!("debug_{n}.png"));
                if let Ok(png) = tab.capture_screenshot(CaptureScreenshotFormatOption::Png, None, None, true) {
                    let _ = std::fs::write(&shot, png);
                }
                log!("  ERROR: {e}\n  captura: {}", shot.display());
                failed.push(req.clone());
            }
        }
    }

    log!("Terminado: {} bien, {} con error.", total - failed.len(), failed.len());
    for req in &failed {
        log!("  - {req}");
    }
    Ok(if failed.is_empty() { 0 } else { 1 })
}

fn main() -> ExitCode {
    match run(Cli::parse()) {
        Ok(code) => ExitCode::from(code),
        Err(e) => {
            log!("ERROR: {e}");
            ExitCode::from(1)
        }
    }
}
