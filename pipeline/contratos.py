"""Contratos de datos de la capa bronze (pandera).

Se validan ANTES de escribir el parquet: si el MINEM cambia el formato de un
Excel, el pipeline se detiene aquí con un error claro en vez de cargar basura.
"""
from __future__ import annotations

import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

_anio = Column(int, Check.in_range(1990, 2100), coerce=True)
_mes = Column(int, Check.in_range(1, 12), coerce=True)
_origen = Column(str, nullable=False)

CONTRATOS: dict[str, DataFrameSchema] = {
    "produccion_minera": DataFrameSchema({
        "mineral": Column(str),
        # El MINEM escribe la unidad de varias formas según el año ("Grs.f.", "GR. FINOS",
        # "g FINOS"...): se acepta toda variante que se traduzca sin ambigüedad a t, g o kg.
        "unidad_medida": Column(str, Check.str_matches(r"(?i)^\s*(TMF|GRS?\.?\s*F|G\s+FINOS|KG\.?\s*F|KG\s+FINOS)")),
        "etapa": Column(str),
        "titular": Column(str),
        "unidad_minera": Column(str),
        "departamento": Column(str),
        "anio": _anio, "mes": _mes,
        "cantidad": Column(float, Check.ge(0), nullable=True, coerce=True),
        "_archivo_origen": _origen,
    }, checks=Check(lambda df: len(df) > 1000, error="Muy pocas filas de producción")),

    "bem_produccion_nacional": DataFrameSchema({
        "anio": _anio,
        "mineral": Column(str),
        "cantidad": Column(float, Check.ge(0), nullable=True, coerce=True),
        "preliminar": Column(bool),
        "_archivo_origen": _origen,
    }, checks=Check(lambda df: {"COBRE", "ORO", "ZINC", "PLATA"} <= set(df["mineral"]),
                    error="Faltan metales principales en la tabla del BEM")),

    "empleo_minero": DataFrameSchema({
        "departamento": Column(str),
        "anio": _anio, "mes": _mes,
        "trabajadores": Column(float, Check.ge(0), coerce=True),
        "_archivo_origen": _origen,
    }, checks=Check(lambda df: df["departamento"].nunique() >= 20, error="Faltan departamentos")),

    "accidentes_mortales": DataFrameSchema({
        "anio": _anio,
        "n_accidente": Column(int, Check.ge(1), coerce=True),
        "titular": Column(str, nullable=True),
        "victimas": Column(int, Check.in_range(1, 200), coerce=True),
        "_archivo_origen": _origen,
    }, strict=False, unique=["anio", "n_accidente"],
        # Privacidad: ninguna columna con nombres de víctimas puede llegar a bronze
        checks=Check(lambda df: not any("victima" in c.lower() and c != "victimas" for c in df.columns),
                     error="Columna con datos personales en accidentes")),

    "series_bcrp": DataFrameSchema({
        "codigo_serie": Column(str),
        "serie": Column(str),
        "anio": _anio, "mes": _mes,
        "valor": Column(float, Check.gt(0), nullable=True, coerce=True),
        "_archivo_origen": _origen,
    }, unique=["codigo_serie", "anio", "mes"]),
}


def validar(nombre: str, df):
    """Valida y devuelve el DataFrame (lazy=True reporta todos los errores juntos)."""
    try:
        return CONTRATOS[nombre].validate(df, lazy=True)
    except pa.errors.SchemaErrors as e:
        resumen = e.failure_cases[["column", "check", "failure_case"]].head(15).to_string()
        raise ValueError(f"El contrato de '{nombre}' no se cumple:\n{resumen}") from None
