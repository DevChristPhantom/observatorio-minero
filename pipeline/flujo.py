"""Flujo ETL completo, orquestado con Prefect.

    python -m pipeline.flujo              # usa los archivos ya descargados (caché)
    python -m pipeline.flujo --refrescar  # vuelve a descargar todo

Pasos: extraer (con reintentos) -> validar contrato -> escribir bronze (parquet)
       -> dbt build (silver + gold + tests) -> exportar marts para el dashboard.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
from prefect import flow, get_run_logger, task

from . import extractores
from .config import BRONZE, DATA, DBT_DIR, DUCKDB, MARTS, RAIZ
from .contratos import validar

FUENTES = {
    "produccion_minera": extractores.produccion_minera,
    "bem_produccion_nacional": extractores.bem_produccion_nacional,
    "empleo_minero": extractores.empleo_minero,
    "accidentes_mortales": extractores.accidentes_mortales,
    "series_bcrp": lambda refrescar=False: extractores.series_bcrp(),
}


@task(retries=2, retry_delay_seconds=30, task_run_name="extraer-{nombre}")
def extraer(nombre: str, refrescar: bool) -> dict:
    log = get_run_logger()
    df = FUENTES[nombre](refrescar=refrescar)
    df = validar(nombre, df)
    BRONZE.mkdir(parents=True, exist_ok=True)
    destino = BRONZE / f"{nombre}.parquet"
    tmp = destino.with_suffix(".tmp")
    df["_extraido_en"] = dt.datetime.now(dt.timezone.utc)
    df.to_parquet(tmp, index=False)
    tmp.replace(destino)  # escritura atómica: nunca queda un parquet a medias
    log.info("%s: %s filas -> %s", nombre, f"{len(df):,}", destino.name)
    return {"fuente": nombre, "filas": len(df), "archivos": sorted(df["_archivo_origen"].unique().tolist())}


@task(task_run_name="dbt-build")
def dbt_build() -> dict:
    """Ejecuta dbt build (modelos + tests) en un subproceso desde la raíz del proyecto.

    En un subproceso, dbt suelta la conexión a DuckDB al terminar (DuckDB no permite
    abrir el mismo archivo con configuraciones distintas en un mismo proceso).
    """
    log = get_run_logger()
    dbt = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
    entorno = {**os.environ, "OBS_DATA": str(DATA.relative_to(RAIZ)).replace("\\", "/"), "NO_COLOR": "1"}
    run_results = DBT_DIR / "target" / "run_results.json"
    run_results.unlink(missing_ok=True)  # que nunca se lea el resultado de una ejecución anterior
    proc = subprocess.run(
        [str(dbt), "build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)],
        cwd=RAIZ, env=entorno, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if not run_results.exists():  # dbt falló antes de ejecutar (p. ej. error de compilación)
        raise RuntimeError("dbt no llegó a ejecutarse:\n" + (proc.stdout + proc.stderr)[-3000:])
    resultados = json.loads(run_results.read_text(encoding="utf-8"))["results"]
    estados: dict[str, int] = {}
    for r in resultados:
        estados[r["status"]] = estados.get(r["status"], 0) + 1
    log.info("dbt build: %s", estados)
    if proc.returncode != 0:
        fallos = [f"{r['unique_id']}: {r.get('message')}" for r in resultados if r["status"] in ("error", "fail")]
        raise RuntimeError("dbt build falló:\n" + "\n".join(fallos or [proc.stdout[-3000:]]))
    return estados


@task(task_run_name="exportar-marts")
def exportar_marts() -> list[str]:
    """Copia la capa gold a parquet (data/marts) para que el dashboard no dependa de la BD."""
    MARTS.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(DUCKDB), read_only=True) as con:
        tablas = [t for (t,) in con.execute(
            "select table_name from information_schema.tables where table_schema = 'gold' order by 1").fetchall()]
        for t in tablas:
            destino = (MARTS / f"{t}.parquet").as_posix()
            con.execute(f"copy gold.{t} to '{destino}' (format parquet, compression zstd)")
    return tablas


@flow(name="observatorio-minero", log_prints=True)
def pipeline(refrescar: bool = False, solo: list[str] | None = None) -> dict:
    fuentes = solo or list(FUENTES)
    extraidos = [extraer.submit(n, refrescar) for n in fuentes]
    resumen = {"extraccion": [e.result() for e in extraidos]}
    resumen["dbt"] = dbt_build()
    resumen["marts"] = exportar_marts()
    resumen["ejecutado_en"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    (MARTS / "_ultima_ejecucion.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
    return resumen


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--refrescar", action="store_true", help="vuelve a descargar los archivos de origen")
    p.add_argument("--solo", nargs="+", choices=list(FUENTES), help="extrae solo estas fuentes")
    a = p.parse_args()
    pipeline(refrescar=a.refrescar, solo=a.solo)


if __name__ == "__main__":
    main()
