"""Pruebas de los parsers con Excel sintéticos (no necesitan internet)."""
from __future__ import annotations

import datetime as dt

import openpyxl
import pytest

from pipeline import extractores as ex
from pipeline.contratos import validar

MESES = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO",
         "SETIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]


def _excel(ruta, filas):
    wb = openpyxl.Workbook()
    for f in filas:
        wb.active.append(list(f))
    wb.save(ruta)
    return ruta


@pytest.mark.parametrize("nombre, esperado", [
    ("5472883-2021.zip", 2021), ("5472883-2025(2).zip", 2025), ("5472883-ene-set-2026.zip", 2026),
    ("5472883-2001-2020.7z", None), ("5472883-1900-2022.7z", None), ("Fax_2019.xls", 2019),
])
def test_anio_unico(nombre, esperado):
    assert ex._anio_unico(nombre) == esperado


def test_produccion_formato_largo_y_meses_no_publicados(tmp_path):
    enc = ["MINERAL", "UNIDAD DE MEDIDA", "ETAPA", "PROCESO", "ESTRATO", "TITULAR", "UNIDAD MINERA",
           "DEPARTAMENTO", "PROVINCIA", "DISTRITO", *MESES]
    ruta = _excel(tmp_path / "p.xlsx", [
        [None], ["PRODUCCIÓN METÁLICA - ENERO A MARZO"], [None], enc,
        ["COBRE", "TMF", "CONCENTRACIÓN", "FLOTACIÓN", "RÉGIMEN GENERAL", " MINERA X S.A. ", "MINA X",
         "CUSCO", "ESPINAR", "ESPINAR", 10.5, 11, 12, *([None] * 9)],
        [None],
        ["FUENTE: DGM"],
    ])
    df = ex._leer_produccion(ruta, 2026)
    assert len(df) == 3                      # solo los meses publicados
    assert df["mes"].tolist() == [1, 2, 3]
    assert df["titular"].iloc[0] == "MINERA X S.A."
    assert df["cantidad"].sum() == pytest.approx(33.5)


def test_produccion_rechaza_encabezado_distinto(tmp_path):
    ruta = _excel(tmp_path / "p.xlsx", [["MINERAL", "OTRA COSA", "ENERO"], ["COBRE", "x", 1]])
    with pytest.raises(ValueError, match="Encabezado inesperado"):
        ex._leer_produccion(ruta, 2026)


def test_accidentes_una_fila_por_accidente_sin_nombres(tmp_path):
    enc = ["Nº", "FECHA ACCIDENTE", "TITULAR MINERO", "CONCESIÓN / UEA", "Nº VIC.", "VICTIMA", "EMPRESA",
           "TIPO EMPRESA", "CLASIFICACIÓN SEGÚN TIPO"]
    ruta = _excel(tmp_path / "a.xlsx", [
        ["FAX COYUNTURAL DE ACCIDENTES MORTALES"], enc,
        [1, "11/01/2023", "MINERA A S.A.C.", "PATAY", 1, "PEREZ, JUAN", "CONTRATA SAC", "Contratista Minero", "DERRUMBE"],
        [2, "06/05/2023", "MINERA B S.A.C.", "ALPACAY", 3, "QUISPE, ANA", "SERV. GOLD", "Contratista Minero", "INHALACIÓN"],
        [None, None, None, None, None, "MAMANI, LUIS", "SERV. GOLD", "Contratista Minero", None],
        [None, None, None, None, None, "ROJAS, EVA", "SERV. GOLD", "Contratista Minero", None],
    ])
    df = ex._leer_accidentes(ruta, 2023)
    assert df["victimas"].tolist() == [1, 3]
    assert df["fecha_accidente"].iloc[0] == dt.date(2023, 1, 11)
    texto = df.astype(str).to_string()
    for nombre in ("PEREZ", "QUISPE", "MAMANI", "ROJAS"):
        assert nombre not in texto           # los nombres de las víctimas no se copian
    validar("accidentes_mortales", df)


def test_accidentes_sin_columna_de_conteo_cuenta_filas(tmp_path):
    enc = ["N°", "FECHA", "TITULAR", "VICTIMA", "TIPO DE ACCIDENTE"]
    ruta = _excel(tmp_path / "a.xlsx", [
        enc,
        [1, "02/03/2010", "MINERA C", "X, Y", "CAIDA"],
        [None, None, None, "Z, W", None],
        [2, "05/04/2010", "MINERA D", "K, L", "GOLPE"],
    ])
    df = ex._leer_accidentes(ruta, 2010)
    assert df["victimas"].tolist() == [2, 1]


def test_empleo_descarta_promedios_y_totales(tmp_path):
    ruta = _excel(tmp_path / "e.xlsx", [
        [None], ["CUADRO HISTÓRICO"], [None],
        ["Departamentos", 2025, None, "Promedio 2025", 2026, None],
        [None, "Ene.", "Feb.", None, "Ene.", "Feb."],
        ["CUSCO", 100, 110, 105, 120, 130],
        ["TOTAL", 100, 110, 105, 120, 130],
    ])
    from unittest import mock
    with mock.patch.object(ex.descarga, "enlaces_de_pagina", return_value=["https://cdn/x/e.xlsx"]), \
         mock.patch.object(ex.descarga, "descargar", return_value=ruta):
        df = ex.empleo_minero()
    assert len(df) == 4
    assert set(df["anio"]) == {2025, 2026}
    assert df.loc[(df.anio == 2026) & (df.mes == 2), "trabajadores"].item() == 130
