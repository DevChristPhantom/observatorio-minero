"""Rutas y catálogo de fuentes del pipeline."""
from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DATA = RAIZ / "data"
RAW = DATA / "raw"          # archivos tal cual se descargan (no se versionan)
BRONZE = DATA / "bronze"    # parquet tabular, sin transformar el significado
MARTS = DATA / "marts"      # exportación de la capa gold para el dashboard
DUCKDB = DATA / "observatorio.duckdb"
DBT_DIR = RAIZ / "transform"

# Primer año que se procesa de la producción por unidad minera
ANIO_INICIO = 2021

USER_AGENT = "observatorio-minero/1.0 (+proyecto academico; datos abiertos)"

# Páginas de gob.pe donde el MINEM publica cada dataset. Los enlaces a los
# archivos cambian cuando el MINEM vuelve a subirlos, así que el extractor los
# descubre leyendo la página en lugar de usar URLs fijas.
PAGINAS_MINEM = {
    "produccion": "https://www.gob.pe/institucion/minem/informes-publicaciones/5472883-produccion-minera",
    "empleo": "https://www.gob.pe/institucion/minem/informes-publicaciones/4291678-empleo-minero",
    "accidentes": "https://www.gob.pe/institucion/minem/informes-publicaciones/4646331-estadisticas-de-accidentes-mortales-en-el-sector-minero",
    # Boletín Estadístico Minero de cierre de año: trae la serie nacional desde 2000
    "bem": "https://www.gob.pe/institucion/minem/informes-publicaciones/7779621-boletin-estadistico-minero-diciembre-2025",
}

# Series mensuales del BCRP (API pública de estadísticas)
BCRP_API = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api/{codigo}/json/{desde}/{hasta}"
SERIES_BCRP = {
    "PN01652XM": ("cobre", "¢US$/lb"),
    "PN01653XM": ("estano", "¢US$/lb"),
    "PN01654XM": ("oro", "US$/oz troy"),
    "PN01655XM": ("plata", "US$/oz troy"),
    "PN01656XM": ("plomo", "¢US$/lb"),
    "PN01657XM": ("zinc", "¢US$/lb"),
    "PN01210PM": ("tipo_cambio", "S/ por US$"),
}
