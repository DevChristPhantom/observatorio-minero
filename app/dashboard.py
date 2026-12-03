"""Dashboard del Observatorio Minero del Perú (lee la capa gold exportada en data/marts)."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

MARTS = Path(__file__).resolve().parents[1] / "data" / "marts"
AZUL, VERDE, NARANJA, ROJO, GRIS = "#007AFF", "#34C759", "#FF9500", "#FF3B30", "#8E8E93"
PALETA = [AZUL, NARANJA, VERDE, "#AF52DE", "#5AC8FA", "#FFCC00", ROJO, "#A2845E", GRIS]
# Un color fijo por metal, el mismo en todos los gráficos
COLOR_METAL = {"Cobre": "#C8742B", "Oro": "#E3B505", "Plata": "#8E8E93", "Zinc": "#5AC8FA", "Plomo": "#5856D6",
               "Estaño": "#34C759", "Hierro": "#A2845E", "Molibdeno": "#AF52DE"}
NOMBRE_MINERAL = {"cobre": "Cobre", "oro": "Oro", "plata": "Plata", "zinc": "Zinc", "plomo": "Plomo",
                  "estano": "Estaño", "hierro": "Hierro", "molibdeno": "Molibdeno"}

st.set_page_config(page_title="Observatorio Minero del Perú", page_icon=":material/landscape:", layout="wide")
st.markdown("""
<style>
.kpi {border:1px solid rgba(128,128,128,.18); border-radius:14px; padding:14px 16px; height:100%}
.kpi .t {font-size:.82rem; opacity:.7} .kpi .v {font-size:1.6rem; font-weight:650; letter-spacing:-.02em}
.kpi .s {font-size:.78rem; opacity:.65}
</style>""", unsafe_allow_html=True)


@st.cache_data(ttl=3600)
def q(sql: str) -> pd.DataFrame:
    con = duckdb.connect()
    for p in MARTS.glob("*.parquet"):
        con.execute(f"create view {p.stem} as select * from read_parquet('{p.as_posix()}')")
    return con.execute(sql).df()


def kpi(col, titulo, valor, sub=""):
    col.markdown(f"<div class='kpi'><div class='t'>{titulo}</div><div class='v'>{valor}</div>"
                 f"<div class='s'>{sub}</div></div>", unsafe_allow_html=True)


def usd(v: float) -> str:
    return f"US$ {v / 1e9:,.1f} mil M" if abs(v) >= 1e9 else f"US$ {v / 1e6:,.0f} M"


def var(a: float, b: float) -> str:
    return "" if not b else f"{(a / b - 1) * 100:+.1f} % vs. año anterior"


if not (MARTS / "fct_produccion_mensual.parquet").exists():
    st.error("No hay datos. Ejecuta primero:  python -m pipeline.flujo")
    st.stop()

meta = json.loads((MARTS / "_ultima_ejecucion.json").read_text(encoding="utf-8")) if (MARTS / "_ultima_ejecucion.json").exists() else {}
anios = q("select anio, count(distinct mes) meses from fct_produccion_mensual group by 1 order by 1")

st.title(":blue[:material/landscape:] Observatorio Minero del Perú")
st.caption("Producción por unidad minera, precios, empleo y seguridad — datos abiertos del MINEM y del BCRP, "
           f"procesados con un pipeline ETL (Python + dbt + DuckDB). Última ejecución: {meta.get('ejecutado_en', '—')}")

with st.sidebar:
    st.header("Filtros")
    anio = st.selectbox("Año", anios["anio"].tolist()[::-1],
                        format_func=lambda a: f"{a}" + ("" if int(anios.set_index('anio').at[a, 'meses']) == 12
                                                        else f" (ene–{int(anios.set_index('anio').at[a, 'meses'])})"))
    meses = int(anios.set_index("anio").at[anio, "meses"])
    st.caption("Los años incompletos se comparan con los mismos meses del año anterior.")

tab_res, tab_prod, tab_tit, tab_dep, tab_seg, tab_cal = st.tabs([
    ":material/dashboard: Resumen", ":material/bar_chart: Producción", ":material/apartment: Titulares",
    ":material/map: Departamentos", ":material/health_and_safety: Seguridad", ":material/verified: Calidad de datos"])

# ------------------------------------------------------------------ Resumen
with tab_res:
    tot = q(f"""select anio, sum(valor_usd_estimado) valor,
                   sum(cantidad) filter (where mineral='cobre') cobre,
                   sum(cantidad) filter (where mineral='oro')/31.1034768 oro_oz
            from fct_produccion_mensual where anio in ({anio}, {anio - 1}) and mes <= {meses} group by 1""").set_index("anio")
    emp = q(f"select anio, sum(trabajadores)/count(distinct fecha) t from mart_departamento_mensual "
            f"where anio in ({anio}, {anio - 1}) and month(fecha) <= {meses} and trabajadores is not null group by 1").set_index("anio")
    g = lambda df, a, c: float(df.at[a, c]) if a in df.index and pd.notna(df.at[a, c]) else 0.0
    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Valor estimado de la producción", usd(g(tot, anio, "valor")), var(g(tot, anio, "valor"), g(tot, anio - 1, "valor")))
    kpi(c2, "Cobre (contenido fino)", f"{g(tot, anio, 'cobre') / 1e6:,.2f} Mt", var(g(tot, anio, "cobre"), g(tot, anio - 1, "cobre")))
    kpi(c3, "Oro", f"{g(tot, anio, 'oro_oz') / 1e6:,.2f} M oz", var(g(tot, anio, "oro_oz"), g(tot, anio - 1, "oro_oz")))
    kpi(c4, "Empleo directo promedio", f"{g(emp, anio, 't'):,.0f}", var(g(emp, anio, "t"), g(emp, anio - 1, "t")))

    st.write("")
    izq, der = st.columns([3, 2])
    mensual = q("""select fecha, mineral, sum(valor_usd_estimado)/1e6 valor from fct_produccion_mensual
                   where valor_usd_estimado is not null group by 1,2 order by 1""")
    mensual["mineral"] = mensual["mineral"].map(NOMBRE_MINERAL).fillna(mensual["mineral"])
    orden = mensual.groupby("mineral")["valor"].sum().sort_values(ascending=False).index.tolist()
    fig = px.area(mensual, x="fecha", y="valor", color="mineral", color_discrete_map=COLOR_METAL,
                  labels={"valor": "US$ millones", "fecha": "", "mineral": ""},
                  category_orders={"mineral": orden}, title="Valor mensual estimado de la producción por metal")
    izq.plotly_chart(fig.update_layout(legend_orientation="h", legend_y=-0.15), use_container_width=True)

    precios = q("select fecha, mineral, cotizacion, unidad_cotizacion from fct_precios_mensual "
                "where mineral in ('cobre','oro','plata','zinc') order by fecha")
    base = precios.sort_values("fecha").groupby("mineral")["cotizacion"].transform("first")
    precios["indice"] = precios["cotizacion"] / base * 100
    precios["mineral"] = precios["mineral"].map(NOMBRE_MINERAL)
    fig = px.line(precios, x="fecha", y="indice", color="mineral", color_discrete_map=COLOR_METAL,
                  labels={"indice": "Índice (inicio = 100)", "fecha": "", "mineral": ""},
                  title="Cotizaciones internacionales (BCRP)")
    der.plotly_chart(fig.update_layout(legend_orientation="h", legend_y=-0.15), use_container_width=True)
    st.caption("El valor es una **estimación**: contenido fino × cotización internacional del mes. "
               "No descuenta costos de tratamiento, fletes ni pagables del concentrado.")

# ------------------------------------------------------------------ Producción
with tab_prod:
    mineral = st.segmented_control("Metal", ["cobre", "oro", "plata", "zinc", "plomo", "molibdeno", "hierro", "estano"],
                                   default="cobre", format_func=lambda m: NOMBRE_MINERAL.get(m, m))
    mineral = mineral or "cobre"
    hist = q(f"select anio, cantidad, unidad, preliminar from mart_produccion_nacional_anual where mineral = '{mineral}' order by anio")
    unidad = hist["unidad"].iloc[0] if len(hist) else "t"
    hist["Cifra"] = hist["preliminar"].map({True: "Preliminar", False: "Oficial"})
    fig = px.bar(hist, x="anio", y="cantidad", color="Cifra", color_discrete_map={"Oficial": COLOR_METAL[NOMBRE_MINERAL[mineral]], "Preliminar": GRIS},
                 labels={"cantidad": f"Producción ({unidad} finos)", "anio": "", "Cifra": ""},
                 title=f"{NOMBRE_MINERAL[mineral]}: producción nacional anual desde 2000 (BEM)")
    st.plotly_chart(fig.update_layout(showlegend=bool(hist["preliminar"].any())), use_container_width=True)

    top = q(f"""select u.unidad_minera || ' — ' || u.titular as unidad, u.departamento, sum(f.cantidad) cantidad
               from fct_produccion_mensual f join dim_unidad_minera u using (unidad_minera_id)
               where f.mineral = '{mineral}' and f.anio = {anio}
               group by all order by cantidad desc limit 15""")
    fig = px.bar(top.iloc[::-1], x="cantidad", y="unidad", color="departamento", orientation="h",
                 color_discrete_sequence=PALETA, labels={"cantidad": f"{unidad} finos", "unidad": "", "departamento": ""},
                 title=f"Top 15 unidades mineras de {NOMBRE_MINERAL[mineral].lower()} en {anio}")
    fig.update_yaxes(categoryorder="total ascending")  # el color por departamento no debe romper el orden
    st.plotly_chart(fig.update_layout(height=520, yaxis_tickfont_size=11), use_container_width=True)

# ------------------------------------------------------------------ Titulares
with tab_tit:
    rk = q(f"""select ranking_valor as "#", titular as "Titular", valor_usd_estimado/1e6 as "Valor (US$ M)",
                  participacion_valor as "Part.", fatalidades as "Fatalidades",
                  coalesce(cobre_t, 0) as "Cobre (t)", coalesce(oro_oz, 0) as "Oro (oz)",
                  coalesce(zinc_t, 0) as "Zinc (t)", coalesce(plata_oz, 0) as "Plata (oz)", n_unidades as "Unid."
              from mart_titular_anual where anio = {anio} order by ranking_valor limit 50""")
    st.subheader(f"Ranking de titulares por valor estimado — {anio}")
    compacto = st.column_config.NumberColumn(format="compact", width="small")
    st.dataframe(rk, hide_index=True, use_container_width=True, height=560, column_config={
        "#": st.column_config.NumberColumn(width=40),
        "Titular": st.column_config.TextColumn(width="large"),
        "Valor (US$ M)": st.column_config.ProgressColumn(format="%.0f", min_value=0, max_value=float(rk["Valor (US$ M)"].max() or 1)),
        "Part.": st.column_config.NumberColumn(format="percent", width="small"),
        "Cobre (t)": compacto, "Oro (oz)": compacto, "Zinc (t)": compacto, "Plata (oz)": compacto,
        "Unid.": st.column_config.NumberColumn(width="small"),
        "Fatalidades": st.column_config.NumberColumn(format="%d", width="small"),
    })
    if rk["Fatalidades"].isna().all():
        st.caption("Las estadísticas de accidentes mortales del MINEM llegan hasta 2024; por eso no hay fatalidades para este año.")

# ------------------------------------------------------------------ Departamentos
with tab_dep:
    dep = q(f"""select departamento, sum(valor_usd_estimado)/1e6 valor, avg(trabajadores) trabajadores,
                   sum(valor_usd_estimado)/nullif(avg(trabajadores), 0)/1e3 valor_por_trabajador
            from mart_departamento_mensual where anio = {anio} group by 1 having sum(valor_usd_estimado) > 0
            order by valor desc""")
    izq, der = st.columns(2)
    fig = px.bar(dep, x="valor", y="departamento", orientation="h", color_discrete_sequence=[AZUL],
                 labels={"valor": "US$ millones", "departamento": ""}, title=f"Valor estimado por departamento — {anio}")
    izq.plotly_chart(fig.update_layout(height=620, yaxis_autorange="reversed"), use_container_width=True)
    fig = px.scatter(dep.dropna(), x="trabajadores", y="valor", size="valor", text="departamento",
                     color_discrete_sequence=[NARANJA], labels={"trabajadores": "Empleo directo promedio", "valor": "US$ millones"},
                     title="Valor vs. empleo directo por departamento")
    der.plotly_chart(fig.update_traces(textposition="top center", textfont_size=10).update_layout(height=620),
                     use_container_width=True)

# ------------------------------------------------------------------ Seguridad
with tab_seg:
    acc = q("select anio, sum(victimas) fatalidades, count(*) accidentes from fct_accidentes_mortales group by 1 order by 1")
    izq, der = st.columns([3, 2])
    fig = px.bar(acc, x="anio", y="fatalidades", color_discrete_sequence=[ROJO],
                 labels={"fatalidades": "Fatalidades", "anio": ""}, title="Fatalidades en minería por año (MINEM)")
    izq.plotly_chart(fig, use_container_width=True)
    tipos = q("""select tipo_accidente, sum(victimas) fatalidades from fct_accidentes_mortales
                 where anio >= (select max(anio) - 4 from fct_accidentes_mortales) and tipo_accidente is not null
                   and tipo_accidente not ilike 'OTRAS FORMAS%' and tipo_accidente not ilike 'OTROS%'
                 group by 1 order by 2 desc limit 8""")
    tipos["tipo_accidente"] = tipos["tipo_accidente"].str.split("(").str[0].str.strip().str.capitalize().str[:45]
    fig = px.bar(tipos.iloc[::-1], x="fatalidades", y="tipo_accidente", orientation="h", color_discrete_sequence=[NARANJA],
                 labels={"fatalidades": "Fatalidades", "tipo_accidente": ""}, title="Principales causas clasificadas (últimos 5 años)")
    der.plotly_chart(fig, use_container_width=True)
    emp_tipo = q("""select anio, coalesce(tipo_empresa, 'Sin dato') tipo_empresa, sum(victimas) fatalidades
                    from fct_accidentes_mortales group by all order by 1""")
    fig = px.bar(emp_tipo, x="anio", y="fatalidades", color="tipo_empresa", color_discrete_sequence=PALETA,
                 labels={"fatalidades": "Fatalidades", "anio": "", "tipo_empresa": ""},
                 title="Fatalidades según el empleador de la víctima")
    st.plotly_chart(fig.update_layout(legend_orientation="h", legend_y=-0.15), use_container_width=True)
    st.caption("Fuente: fax coyuntural de accidentes mortales del MINEM. Por privacidad, el pipeline "
               "elimina los nombres de las víctimas en la extracción: solo se conservan conteos.")

# ------------------------------------------------------------------ Calidad
with tab_cal:
    st.subheader("Conciliación con la cifra oficial del BEM")
    st.caption("La suma de la producción reportada por cada unidad minera se compara con la producción nacional "
               "publicada en el Boletín Estadístico Minero. Un test de dbt falla si la diferencia supera 2 %.")
    con = q("""select anio as "Año", mineral, unidad as "Unidad", cantidad_calculada, cantidad_bem, diferencia_pct
               from mart_conciliacion_bem
               where meses = 12 and cantidad_bem is not null
                 and mineral in ('cobre','oro','plata','zinc','plomo','molibdeno','hierro','estano')
               order by anio desc, mineral""")
    con["Metal"] = con.pop("mineral").map(NOMBRE_MINERAL)
    con["Estado"] = con["diferencia_pct"].abs().le(0.02).map({True: "✅ Concilia", False: "❌ Revisar"})
    con = con[["Año", "Metal", "Unidad", "cantidad_calculada", "cantidad_bem", "diferencia_pct", "Estado"]]
    ok = (con["Estado"] == "✅ Concilia").mean()
    c1, c2, c3 = st.columns(3)
    kpi(c1, "Comparaciones año–metal", f"{len(con)}", "años completos con cifra BEM")
    kpi(c2, "Concilian (±2 %)", f"{ok:.0%}", "test de dbt: conciliacion_con_bem")
    kpi(c3, "Diferencia máxima", f"{con['diferencia_pct'].abs().max():.2%}", "el archivo por unidad se ajustó después de publicarse el BEM")
    st.write("")
    con["diferencia_pct"] = con["diferencia_pct"] * 100  # en puntos porcentuales para el formato
    con[["cantidad_calculada", "cantidad_bem"]] = con[["cantidad_calculada", "cantidad_bem"]].round(0).astype("int64")
    st.dataframe(con, hide_index=True, use_container_width=True, height=420, column_config={
        "Año": st.column_config.NumberColumn(format="%d"),
        "cantidad_calculada": st.column_config.NumberColumn("Suma por unidad minera", format="localized"),
        "cantidad_bem": st.column_config.NumberColumn("BEM oficial", format="localized"),
        "diferencia_pct": st.column_config.NumberColumn("Diferencia", format="%.3f %%"),
    })
    if meta:
        st.subheader("Última ejecución del pipeline")
        c1, c2 = st.columns(2)
        fuentes = pd.DataFrame(meta.get("extraccion", []))
        c1.dataframe(fuentes[["fuente", "filas"]], hide_index=True, use_container_width=True,
                     column_config={"filas": st.column_config.NumberColumn("Filas en bronze", format="localized")})
        dbt = meta.get("dbt", {})
        c2.dataframe(pd.DataFrame({"Resultado dbt": list(dbt), "Cantidad": list(dbt.values())}),
                     hide_index=True, use_container_width=True)
