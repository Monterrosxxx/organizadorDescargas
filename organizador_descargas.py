"""
organizador_descargas.py
========================
Recorre la carpeta de Descargas (M:\\PC\\Descargas), clasifica cada
archivo segun su extension y lo mueve a una subcarpeta categorizada
dentro del Escritorio (M:\\PC\\Escritorio).

Solo se crea una carpeta de categoria en el Escritorio si realmente
existe al menos un archivo de ese tipo en Descargas. Si no hay archivos
para una categoria, se registra en el log y la carpeta NO se crea.

Las carpetas ya existentes en el Escritorio nunca se duplican; los
archivos simplemente se depositan dentro de ellas.

Uso desde terminal (parado en la carpeta del script):
    python organizador_descargas.py
    python organizador_descargas.py --dry-run
"""

import shutil
import argparse
import logging
from pathlib import Path
from collections import defaultdict


# ---------------------------------------------------------------------------
# Rutas principales
# ---------------------------------------------------------------------------

# Carpeta que se va a escanear en busca de archivos
DESCARGAS = Path(r"M:\PC\Descargas")

# Carpeta donde se crearan las subcarpetas de destino
ESCRITORIO = Path(r"M:\PC\Escritorio")

# Carpeta donde vive este script (se usa para guardar el log)
CARPETA_SCRIPT = Path(__file__).parent.resolve()


# ---------------------------------------------------------------------------
# Configuracion de logging
# ---------------------------------------------------------------------------
# El log se guarda junto al script Y se imprime en consola al mismo tiempo.

LOG_PATH = CARPETA_SCRIPT / "organizador.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  [%(levelname)-8s]  %(message)s",
    datefmt="%d/%m/%Y %H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_PATH, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Mapa de categorias: nombre de carpeta destino -> extensiones reconocidas
# ---------------------------------------------------------------------------

CATEGORIAS: dict[str, list[str]] = {
    "PDFs":        [".pdf"],
    "Imagenes":    [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg",
                    ".webp", ".tiff", ".tif", ".ico", ".heic", ".heif"],
    "Videos":      [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv",
                    ".webm", ".m4v", ".mpeg", ".mpg", ".3gp"],
    "Audio":       [".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma",
                    ".m4a", ".opus", ".aiff"],
    "Documentos":  [".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
                    ".odt", ".ods", ".odp", ".txt", ".rtf", ".csv",
                    ".md", ".epub"],
    "Comprimidos": [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2",
                    ".xz", ".iso"],
    "Programas":   [".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm",
                    ".apk", ".appimage"],
    "Codigo":      [".py", ".js", ".ts", ".html", ".css", ".java", ".c",
                    ".cpp", ".cs", ".php", ".rb", ".go", ".rs", ".sh",
                    ".bat", ".json", ".xml", ".yaml", ".yml", ".sql"],
    "Fuentes":     [".ttf", ".otf", ".woff", ".woff2"],
}

# Indice invertido: extension -> nombre de categoria (se construye una sola vez)
EXTENSION_A_CATEGORIA: dict[str, str] = {
    ext: cat
    for cat, extensiones in CATEGORIAS.items()
    for ext in extensiones
}


# ---------------------------------------------------------------------------
# Funciones auxiliares
# ---------------------------------------------------------------------------

def obtener_categoria(extension: str) -> str:
    """
    Devuelve el nombre de la carpeta destino segun la extension.
    Si no esta en el mapa, devuelve 'Otros'.
    """
    return EXTENSION_A_CATEGORIA.get(extension.lower(), "Otros")


def obtener_ruta_sin_conflicto(destino: Path) -> Path:
    """
    Si ya existe un archivo con el mismo nombre en el destino, agrega
    un sufijo numerico incremental hasta encontrar un nombre libre.
    Ejemplo: 'video.mp4' -> 'video (1).mp4' -> 'video (2).mp4' ...
    """
    if not destino.exists():
        return destino

    base     = destino.stem
    sufijo   = destino.suffix
    carpeta  = destino.parent
    contador = 1

    while True:
        candidato = carpeta / f"{base} ({contador}){sufijo}"
        if not candidato.exists():
            return candidato
        contador += 1


# ---------------------------------------------------------------------------
# Funcion principal
# ---------------------------------------------------------------------------

def organizar(dry_run: bool = False) -> None:
    """
    Escanea DESCARGAS, agrupa los archivos por categoria y los mueve
    a subcarpetas en el ESCRITORIO.

    Solo crea una carpeta en el Escritorio si hay al menos un archivo
    de esa categoria en Descargas. Si una categoria no tiene archivos,
    se registra en el log y se omite por completo.

    Parametros
    ----------
    dry_run : bool
        Si es True, solo registra lo que haria sin mover ni crear nada.
    """

    # Validar que las rutas existan antes de empezar
    if not DESCARGAS.exists():
        log.error("La carpeta de Descargas no fue encontrada: %s", DESCARGAS)
        return

    if not ESCRITORIO.exists():
        log.error("La carpeta del Escritorio no fue encontrada: %s", ESCRITORIO)
        return

    modo = "SIMULACION (dry-run)" if dry_run else "EJECUCION REAL"

    log.info("=" * 60)
    log.info("Inicio del organizador de Descargas")
    log.info("Modo            : %s", modo)
    log.info("Origen          : %s", DESCARGAS)
    log.info("Destino         : %s", ESCRITORIO)
    log.info("=" * 60)

    # Recolectar solo los archivos directos de Descargas (sin entrar en subcarpetas)
    archivos = [item for item in DESCARGAS.iterdir() if item.is_file()]

    if not archivos:
        log.info("No se encontraron archivos en la carpeta de Descargas.")
        return

    log.info("Archivos encontrados en Descargas: %d", len(archivos))

    # -----------------------------------------------------------------------
    # Agrupar archivos por categoria ANTES de mover cualquier cosa.
    # Esto permite saber que carpetas hay que crear y cuales no.
    # -----------------------------------------------------------------------
    grupos: dict[str, list[Path]] = defaultdict(list)

    for archivo in sorted(archivos, key=lambda f: f.name.lower()):
        categoria = obtener_categoria(archivo.suffix)
        grupos[categoria].append(archivo)

    # -----------------------------------------------------------------------
    # Informar que categorias del mapa oficial NO tuvieron ningun archivo.
    # Esas categorias no generaran ninguna carpeta en el Escritorio.
    # -----------------------------------------------------------------------
    log.info("-" * 60)
    log.info("Verificacion de categorias:")

    categorias_con_archivos = set(grupos.keys())
    todas_las_categorias    = set(CATEGORIAS.keys()) | {"Otros"}

    for cat in sorted(todas_las_categorias):
        if cat not in categorias_con_archivos:
            log.info(
                "  No se encontro ninguna extension para '%s', "
                "la carpeta NO se creara.", cat
            )

    log.info("-" * 60)

    # -----------------------------------------------------------------------
    # Procesar cada categoria que si tiene archivos
    # -----------------------------------------------------------------------
    conteo:  dict[str, int]        = {}
    errores: list[tuple[str, str]] = []

    for categoria in sorted(grupos.keys()):
        archivos_del_grupo = grupos[categoria]
        carpeta_destino    = ESCRITORIO / categoria

        log.info(
            "Procesando categoria '%s': %d archivo(s)",
            categoria, len(archivos_del_grupo)
        )

        # Crear la carpeta en el Escritorio solo si no existe todavia
        if carpeta_destino.exists():
            log.info(
                "  La carpeta '%s' ya existe en el Escritorio, "
                "se usara la existente.", categoria
            )
        else:
            if dry_run:
                log.info(
                    "  [SIMULACION] Se crearia la carpeta en el Escritorio: %s",
                    categoria
                )
            else:
                carpeta_destino.mkdir(parents=True, exist_ok=True)
                log.info("  Carpeta creada en el Escritorio: %s", categoria)

        # Mover cada archivo de este grupo a su carpeta destino
        for archivo in archivos_del_grupo:
            destino_final = obtener_ruta_sin_conflicto(carpeta_destino / archivo.name)

            # Avisar si el nombre fue ajustado para evitar sobreescritura
            if destino_final.name != archivo.name:
                log.info(
                    "  Conflicto de nombre: '%s' se guardara como '%s'",
                    archivo.name,
                    destino_final.name,
                )

            accion = "SIMULACION" if dry_run else "MOVIENDO  "
            log.info(
                "  [%s]  %s  ->  carpeta %s",
                accion, archivo.name, categoria
            )

            conteo[categoria] = conteo.get(categoria, 0) + 1

            if not dry_run:
                try:
                    shutil.move(str(archivo), str(destino_final))
                except PermissionError:
                    msg = "Permiso denegado. Intenta ejecutar como administrador."
                    log.error("  ERROR en '%s': %s", archivo.name, msg)
                    errores.append((archivo.name, msg))
                except Exception as exc:
                    log.error("  ERROR en '%s': %s", archivo.name, exc)
                    errores.append((archivo.name, str(exc)))

    # -----------------------------------------------------------------------
    # Resumen final
    # -----------------------------------------------------------------------
    log.info("=" * 60)
    log.info("RESUMEN DE LA ORGANIZACION")
    log.info("=" * 60)

    total = sum(conteo.values())
    for categoria, cantidad in sorted(conteo.items()):
        log.info("  %-15s  %d archivo(s)", categoria, cantidad)

    log.info("-" * 60)
    log.info("Total movidos    : %d archivo(s)", total)

    if errores:
        log.warning("Errores          : %d", len(errores))
        for nombre, mensaje in errores:
            log.warning("  - %s : %s", nombre, mensaje)
    else:
        log.info("Errores          : 0")

    log.info("=" * 60)
    estado = "simulada" if dry_run else "completada"
    log.info("Organizacion %s. Log guardado en: %s", estado, LOG_PATH)
    log.info("=" * 60)


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=(
            "Recorre M:\\PC\\Descargas y mueve los archivos a carpetas "
            "organizadas por tipo dentro de M:\\PC\\Escritorio."
        )
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula la organizacion sin mover ni crear nada (modo de prueba).",
    )
    args = parser.parse_args()

    organizar(dry_run=args.dry_run)