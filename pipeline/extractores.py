"""Extractores: convierten cada fuente pública en un DataFrame tabular (capa bronze).

Reglas de la capa bronze:
- No se interpreta ni se corrige el dato: se copia tal cual, en formato largo.
- Cada fila lleva su linaje (_archivo_origen) para poder rastrearla.
- Datos personales: los nombres de las víctimas de accidentes NUNCA se escriben.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

from . import descarga
from .config import ANIO_INICIO, BCRP_API, PAGINAS_MINEM, SERIES_BCRP

MESES = {
    "ENERO": 1, "FEBRERO": 2, "MARZO": 3, "ABRIL": 4, "MAYO": 5, "JUNIO": 6, "JULIO": 7,
    "AGOSTO": 8, "SETIEMBRE": 9, "SEPTIEMBRE": 9, "OCTUBRE": 10, "NOVIEMBRE": 11, "DICIEMBRE": 12,
}
MESES_CORTOS = {"ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "MAY": 5, "JUN": 6, "JUL": 7,
                "AGO": 8, "SET": 9, "SEP": 9, "OCT": 10, "NOV": 11, "DIC": 12}


def _clave(texto) -> str:
    """Texto en mayúsculas, sin tildes ni espacios repetidos (para comparar encabezados)."""
    if texto is None:
        return ""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t).strip().upper()


def _filas_excel(ruta: Path, hoja: str | int = 0) -> list[tuple]:
    """Lee todas las filas de una hoja (.xlsx con openpyxl, .xls con xlrd)."""
    if ruta.suffix.lower() == ".xls":
        import xlrd
        libro = xlrd.open_workbook(ruta)
        h = libro.sheet_by_index(hoja) if isinstance(hoja, int) else libro.sheet_by_name(hoja)
        filas = []
        for i in range(h.nrows):
            fila = []
            for c in h.row(i):
                if c.ctype == xlrd.XL_CELL_DATE:
                    fila.append(xlrd.xldate.xldate_as_datetime(c.value, libro.datemode))
                elif c.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                    fila.append(None)
                else:
                    fila.append(c.value)
            filas.append(tuple(fila))
        return filas
    import openpyxl
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    h = libro.worksheets[hoja] if isinstance(hoja, int) else libro[hoja]
    filas = [tuple(f) for f in h.iter_rows(values_only=True)]
    libro.close()
    return filas


def _numero_hojas(ruta: Path) -> int:
    if ruta.suffix.lower() == ".xls":
        import xlrd
        return xlrd.open_workbook(ruta, on_demand=True).nsheets
    import openpyxl
    libro = openpyxl.load_workbook(ruta, read_only=True)
    n = len(libro.sheetnames)
    libro.close()
    return n


def _mes(encabezado: str) -> int | None:
    """'ENERO' -> 1, 'ENE' -> 1, 'SET.' -> 9; 'ACUM. ENE - DIC' -> None."""
    c = encabezado.rstrip(".")
    return MESES.get(c) or (MESES_CORTOS.get(c) if len(c) == 3 else None)


def _anio_unico(nombre: str) -> int | None:
    """'5472883-2025(2).zip' -> 2025; '5472883-2001-2020.7z' -> None (es un rango)."""
    anios = set(re.findall(r"(?<!\d)((?:19|20)\d{2})(?!\d)", nombre))
    return int(anios.pop()) if len(anios) == 1 else None


# ---------------------------------------------------------------- Producción
def produccion_minera(refrescar: bool = False) -> pd.DataFrame:
    """Producción metálica mensual por mineral, titular y unidad minera (MINEM)."""
    marcos = []
    for url in descarga.enlaces_de_pagina(PAGINAS_MINEM["produccion"]):
        anio = _anio_unico(descarga.nombre_archivo(url))
        if anio is None or anio < ANIO_INICIO:
            continue
        archivo = descarga.descargar(url, "produccion", refrescar)
        excels = descarga.extraer_comprimido(archivo) if archivo.suffix.lower() in (".zip", ".7z") else [archivo]
        # "Producción metálica ...xlsx" / "Producción Minera ...xlsx"; nunca "Extracción no metálica"
        metalica = [e for e in excels if _clave(e.name).startswith("PRODUCCION") and "NO METALIC" not in _clave(e.name)]
        if not metalica:
            raise ValueError(f"No se encontró el Excel de producción metálica en {archivo.name}")
        df = _leer_produccion(metalica[0], anio)
        marcos.append(df)
    if not marcos:
        raise RuntimeError("La página de producción no tiene archivos anuales reconocibles")
    return pd.concat(marcos, ignore_index=True)


COLUMNAS_PRODUCCION = {
    "MINERAL": "mineral", "METAL": "mineral", "UNIDAD DE MEDIDA": "unidad_medida", "ETAPA": "etapa", "PROCESO": "proceso",
    "ESTRATO": "estrato", "TITULAR": "titular", "UNIDAD MINERA": "unidad_minera",
    "UNIDAD": "unidad_minera", "DEPARTAMENTO": "departamento", "REGION": "departamento",
    "PROVINCIA": "provincia", "DISTRITO": "distrito",
}


def _leer_produccion(ruta: Path, anio: int) -> pd.DataFrame:
    filas = _filas_excel(ruta)
    i_enc = next((i for i, f in enumerate(filas[:30]) if f and _clave(f[0]) in ("MINERAL", "METAL")), None)
    if i_enc is None:
        raise ValueError(f"{ruta.name}: no se encontró la fila de encabezado (MINERAL/METAL)")
    enc = [_clave(c) for c in filas[i_enc]]
    dim = {j: COLUMNAS_PRODUCCION[c] for j, c in enumerate(enc) if c in COLUMNAS_PRODUCCION}
    mes = {j: _mes(c) for j, c in enumerate(enc) if _mes(c)}
    if len(mes) != 12 or "titular" not in dim.values():
        raise ValueError(f"Encabezado inesperado en {ruta.name}: {enc}")
    registros = []
    for f in filas[i_enc + 1:]:
        if not f or f[0] is None or all(f[j] is None for j in dim if dim[j] == "unidad_medida"):
            continue  # filas en blanco y notas al pie ("FUENTE:", "Cifras preliminares")
        base = {nombre: f[j] for j, nombre in dim.items()}
        for j, m in mes.items():
            if f[j] is None:  # meses aún no publicados
                continue
            registros.append({**base, "anio": anio, "mes": m, "cantidad": f[j]})
    df = pd.DataFrame(registros)
    df["cantidad"] = pd.to_numeric(df["cantidad"], errors="coerce")
    for c in set(dim.values()):
        df[c] = df[c].astype("string").str.strip()
    df["_archivo_origen"] = ruta.name
    return df


# ---------------------------------------------------------------- Serie nacional (BEM)
def bem_produccion_nacional(refrescar: bool = False) -> pd.DataFrame:
    """Tabla 01 del Boletín Estadístico Minero: producción nacional anual por mineral."""
    url = next(u for u in descarga.enlaces_de_pagina(PAGINAS_MINEM["bem"]) if u.lower().endswith(".xlsx"))
    ruta = descarga.descargar(url, "bem", refrescar)
    filas = _filas_excel(ruta, "1. PRODUCCIÓN METÁLICA")
    i_enc = next(i for i, f in enumerate(filas) if f and _clave(f[0]) == "PERIODO")
    minerales = {j: _clave(c).rstrip("*") for j, c in enumerate(filas[i_enc]) if j > 0 and c}
    unidades = {j: filas[i_enc + 1][j] for j in minerales}
    registros = []
    for f in filas[i_enc + 2:]:
        m = re.fullmatch(r"((?:19|20)\d{2})\*?", str(f[0]).strip()) if f and f[0] is not None else None
        if not m:
            if registros:
                break  # tras los años vienen los meses del año en curso
            continue
        for j, mineral in minerales.items():
            v = f[j] if j < len(f) else None
            registros.append({"anio": int(m.group(1)), "mineral": mineral, "unidad_medida": unidades[j],
                              "cantidad": None if v in (None, "N/D") else float(v),
                              "preliminar": str(f[0]).strip().endswith("*")})
    df = pd.DataFrame(registros)
    df["_archivo_origen"] = ruta.name
    return df


# ---------------------------------------------------------------- Empleo
def empleo_minero(refrescar: bool = False) -> pd.DataFrame:
    """Empleo directo mensual por departamento (MINEM), formato ancho -> largo."""
    url = next(u for u in descarga.enlaces_de_pagina(PAGINAS_MINEM["empleo"]) if u.lower().endswith((".xlsx", ".xls")))
    ruta = descarga.descargar(url, "empleo", refrescar)
    filas = _filas_excel(ruta)
    i_enc = next(i for i, f in enumerate(filas) if f and _clave(f[0]).startswith("DEPARTAMENTO"))
    anios, anio = {}, None
    for j, c in enumerate(filas[i_enc]):
        if isinstance(c, (int, float)) and 2000 <= c <= 2100:
            anio = int(c)
        elif c is not None and "PROMEDIO" in _clave(c):
            anio = None  # columna de promedio anual: se descarta
        if j > 0 and anio is not None:
            anios[j] = anio
    columnas = {}
    for j, c in enumerate(filas[i_enc + 1]):
        mes = MESES_CORTOS.get(_clave(c).rstrip(".")[:3]) if c else None
        if j in anios and mes:
            columnas[j] = (anios[j], mes)
    registros = []
    for f in filas[i_enc + 2:]:
        if not f or not f[0] or _clave(f[0]).startswith(("TOTAL", "FUENTE", "NOTA", "*")):
            continue
        for j, (a, m) in columnas.items():
            if j < len(f) and isinstance(f[j], (int, float)):
                registros.append({"departamento": str(f[0]).strip(), "anio": a, "mes": m, "trabajadores": float(f[j])})
    df = pd.DataFrame(registros)
    df["_archivo_origen"] = ruta.name
    return df


# ---------------------------------------------------------------- Accidentes mortales
CAMPOS_ACCIDENTE = ("fecha_accidente", "titular", "concesion_uea", "empresa_empleadora", "tipo_empresa", "tipo_accidente")


def _campo_accidente(encabezado) -> str | None:
    """Mapea los encabezados (que cambian de un año a otro) a nombres estándar.

    Devuelve "_pii" para columnas con nombres de personas: se ignoran siempre.
    """
    c = re.sub(r"[^A-Z0-9 ]", " ", _clave(encabezado))
    c = re.sub(r"\s+", " ", c).strip()
    if not c:
        return None
    if "NOMBRE" in c or c.startswith("VICTIMA") or "APELLIDO" in c:
        return "_pii"
    if re.fullmatch(r"N|NO|NA|NRO|ITEM", c):
        return "_numero"
    if c.startswith("N") and "VIC" in c:
        return "_n_victimas"
    if c.startswith("FEC"):
        return "fecha_accidente"
    if "TITULAR" in c or c == "EMPRESA MINERA":
        return "titular"
    if "CONCESION" in c or c in ("UNIDAD", "UEA", "UNIDAD MINERA", "UEA CONCESION"):
        return "concesion_uea"
    if "CLASIFICACION" in c or "TIPO DE ACCIDENTE" in c or c == "TIPO ACCIDENTE":
        return "tipo_accidente"
    if c.startswith("TIPO"):
        return "tipo_empresa"
    if c.startswith("EMPRESA"):
        return "empresa_empleadora"
    return None


def accidentes_mortales(refrescar: bool = False, desde: int = 2006) -> pd.DataFrame:
    """Accidentes mortales en minería (fax coyuntural del MINEM): una fila por accidente, sin nombres."""
    marcos, errores = [], []
    for url in descarga.enlaces_de_pagina(PAGINAS_MINEM["accidentes"]):
        nombre = descarga.nombre_archivo(url)
        if not re.search(r"fax", nombre, re.I) or not nombre.lower().endswith((".xls", ".xlsx")):
            continue
        anio = _anio_unico(nombre)
        if anio is None or anio < desde:
            continue
        ruta = descarga.descargar(url, "accidentes", refrescar)
        try:
            marcos.append(_leer_accidentes(ruta, anio))
        except ValueError as e:
            errores.append(str(e))
    if errores:  # se reportan todos los formatos desconocidos juntos
        raise ValueError("Formatos de accidentes no reconocidos:\n" + "\n".join(errores))
    return pd.concat(marcos, ignore_index=True)


def _leer_accidentes(ruta: Path, anio: int) -> pd.DataFrame:
    # El detalle suele estar en la primera hoja, pero algunos años lo ponen después
    # de un cuadro resumen: se busca el encabezado en todas las hojas.
    i_enc, mapa, filas = None, {}, []
    for hoja in range(_numero_hojas(ruta)):
        filas = _filas_excel(ruta, hoja)
        for i, f in enumerate(filas[:40]):
            m = {j: _campo_accidente(c) for j, c in enumerate(f or ()) if c not in (None, "")}
            if {"fecha_accidente", "titular"} <= set(m.values()):
                i_enc, mapa = i, m
                break
        if i_enc is not None:
            break
    if i_enc is None:
        raise ValueError(f"{ruta.name}: no se encontró el encabezado (fecha + titular)")
    campos: dict[int, str] = {}
    for j, nombre in mapa.items():
        if nombre in CAMPOS_ACCIDENTE and nombre not in campos.values():
            campos[j] = nombre
    j_num = next((j for j, n in mapa.items() if n == "_numero"), 0)
    j_nvic = next((j for j, n in mapa.items() if n == "_n_victimas"), None)
    # Una fila por accidente. Las filas de continuación (otras víctimas) solo se
    # cuentan; las columnas "_pii" (nombres) nunca se leen.
    registros: list[dict] = []
    for f in filas[i_enc + 1:]:
        if not f or all(c in (None, "") for c in f):
            continue
        num = f[j_num] if j_num < len(f) else None
        if isinstance(num, (int, float)) or (isinstance(num, str) and num.strip().isdigit()):
            fila = {nombre: f[j] for j, nombre in campos.items() if j < len(f)}
            nvic = f[j_nvic] if j_nvic is not None and j_nvic < len(f) else None
            fila.update(anio=anio, n_accidente=int(float(num)),
                        victimas=int(nvic) if isinstance(nvic, (int, float)) and nvic >= 1 else 1,
                        _contar_filas=not isinstance(nvic, (int, float)))
            registros.append(fila)
        elif registros and registros[-1]["_contar_filas"]:
            registros[-1]["victimas"] += 1
    if not registros:
        raise ValueError(f"No se encontraron accidentes en {ruta.name}")
    df = pd.DataFrame(registros).drop(columns="_contar_filas")
    df["fecha_accidente"] = df["fecha_accidente"].map(_fecha)
    for campo in set(CAMPOS_ACCIDENTE) - set(df.columns):
        df[campo] = None  # formatos antiguos sin alguna columna
    for c in df.columns:
        if c not in ("fecha_accidente", "anio", "n_accidente", "victimas"):
            df[c] = df[c].astype("string").str.strip()
    df["_archivo_origen"] = ruta.name
    return df


def _fecha(v) -> dt.date | None:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, str):
        for formato in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y"):
            try:
                return dt.datetime.strptime(v.strip(), formato).date()
            except ValueError:
                pass
    return None


# ---------------------------------------------------------------- BCRP
def series_bcrp(desde: str = f"{ANIO_INICIO - 1}-1", hasta: str | None = None) -> pd.DataFrame:
    """Cotizaciones de metales y tipo de cambio (promedio mensual) desde la API del BCRP."""
    hoy = dt.date.today()
    hasta = hasta or f"{hoy.year}-{hoy.month}"
    registros = []
    for codigo, (serie, unidad) in SERIES_BCRP.items():
        datos = json.loads(descarga.obtener(BCRP_API.format(codigo=codigo, desde=desde, hasta=hasta)).decode("utf-8-sig"))
        for p in datos.get("periods", []):
            mes_txt, anio_txt = p["name"].split(".")
            valor = p["values"][0]
            registros.append({
                "codigo_serie": codigo, "serie": serie, "unidad": unidad,
                "anio": int(anio_txt), "mes": MESES_CORTOS[_clave(mes_txt)[:3]],
                "valor": None if str(valor).lower() in ("n.d.", "nd", "") else float(valor),
            })
    df = pd.DataFrame(registros)
    df["_archivo_origen"] = "api.bcrp"
    return df
