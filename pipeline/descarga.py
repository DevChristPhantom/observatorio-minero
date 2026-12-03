"""Descarga con reintentos, caché local y descubrimiento de enlaces en gob.pe."""
from __future__ import annotations

import re
import time
import zipfile
from pathlib import Path
from urllib.parse import unquote, urljoin

import requests

from .config import RAW, USER_AGENT

_SESION = requests.Session()
_SESION.headers["User-Agent"] = USER_AGENT

RE_ARCHIVO = re.compile(
    r'href="(https://cdn[^"]*?/uploads/document/file/\d+/[^"?]+\.(?:zip|7z|xlsx|xls|XLSX|XLS))(?:\?[^"]*)?"'
)


def obtener(url: str, intentos: int = 4, timeout: int = 120) -> bytes:
    """GET con reintentos exponenciales (gob.pe a veces responde 5xx o corta)."""
    for i in range(intentos):
        try:
            r = _SESION.get(url, timeout=timeout)
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if i == intentos - 1:
                raise
            time.sleep(2 ** (i + 1))
    raise RuntimeError("inalcanzable")


def enlaces_de_pagina(url_pagina: str) -> list[str]:
    """Devuelve los enlaces a archivos (xlsx, xls, zip, 7z) publicados en una página de gob.pe."""
    html = obtener(url_pagina).decode("utf-8", errors="replace")
    vistos: dict[str, None] = {}
    for m in RE_ARCHIVO.finditer(html):
        vistos.setdefault(urljoin(url_pagina, m.group(1)), None)
    return list(vistos)


def nombre_archivo(url: str) -> str:
    return unquote(url.rsplit("/", 1)[-1])


def descargar(url: str, carpeta: str, refrescar: bool = False) -> Path:
    """Guarda el archivo en data/raw/<carpeta>/ y lo reutiliza si ya existe."""
    destino = RAW / carpeta / nombre_archivo(url)
    if destino.exists() and not refrescar:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(destino.suffix + ".part")
    tmp.write_bytes(obtener(url))
    tmp.replace(destino)
    return destino


def extraer_comprimido(archivo: Path) -> list[Path]:
    """Descomprime .zip o .7z en una carpeta hermana y devuelve los archivos Excel."""
    destino = archivo.with_suffix("")
    if not destino.exists():
        destino.mkdir(parents=True)
        if archivo.suffix.lower() == ".zip":
            with zipfile.ZipFile(archivo) as z:
                for info in z.infolist():
                    # Sin el flag UTF-8, Python lee el nombre como cp437. Algunos zip del
                    # MINEM traen nombres UTF-8 sin el flag: si decodifican como UTF-8 se
                    # usan así; si no, el nombre cp437 ya es correcto.
                    if not info.flag_bits & 0x800:
                        try:
                            info.filename = info.filename.encode("cp437").decode("utf-8")
                        except UnicodeDecodeError:
                            pass
                    _extraer_seguro(z, info, destino)
        elif archivo.suffix.lower() == ".7z":
            import py7zr
            with py7zr.SevenZipFile(archivo) as z:
                nombres = [n for n in z.getnames() if _ruta_segura(destino, n)]
                z.extract(path=destino, targets=nombres)
        else:
            raise ValueError(f"Formato no soportado: {archivo}")
    return sorted(p for p in destino.rglob("*") if p.suffix.lower() in (".xlsx", ".xls"))


def _ruta_segura(base: Path, nombre: str) -> bool:
    """Evita rutas que escapen de la carpeta destino (zip slip)."""
    return (base / nombre).resolve().is_relative_to(base.resolve())


def _extraer_seguro(z: zipfile.ZipFile, info: zipfile.ZipInfo, destino: Path) -> None:
    if _ruta_segura(destino, info.filename):
        z.extract(info, destino)
