# Observatorio Minero del Perú

Pipeline **ETL de punta a punta** con datos abiertos del sector minero peruano. Cubre:

- la producción mensual de **cada unidad minera**;
- las cotizaciones internacionales de los metales;
- el empleo por departamento;
- los accidentes mortales.

El pipeline los extrae de fuentes oficiales, los valida, los modela en un data warehouse local y publica un dashboard. Se actualiza solo cada mes con GitHub Actions.

![Dashboard: valor de la producción y cotizaciones](docs/img/resumen.jpg)

## Qué resuelve

Los datos existen, pero están dispersos y son difíciles de usar:
- **En decenas de Excel** con formatos que cambian de un año a otro. Por ejemplo, la columna `MINERAL` pasa a llamarse `METAL`, y los gramos finos aparecen como `Grs.f.`, `GR. FINOS` o `g FINOS`.
- **En una API** (la del BCRP).
- **En archivos que mezclan datos personales** con estadística.

El pipeline los convierte en un modelo único y confiable, con pruebas automáticas que lo demuestran.

| Pregunta | Dónde se responde |
|---|---|
| ¿Cuánto vale la producción minera del Perú y cómo la mueven los precios? | `fct_produccion_mensual` |
| ¿Qué titulares y unidades mineras producen más cobre, oro o zinc? | `mart_titular_anual`, `dim_unidad_minera` |
| ¿Qué regiones generan más valor por trabajador? | `mart_departamento_mensual` |
| ¿Cómo evolucionan las fatalidades y quién emplea a las víctimas (titular o contratista)? | `fct_accidentes_mortales` |
| ¿Cuadran las cifras con las oficiales? | `mart_conciliacion_bem` |

## Arquitectura

```
 Fuentes                     Bronze (parquet)          Silver (dbt, vistas)         Gold (dbt, tablas)
 ───────                     ────────────────          ────────────────────         ──────────────────
 MINEM producción (zip/7z) ─► produccion_minera ──────► stg_produccion ─► int_produccion_mina ─► fct_produccion_mensual
 MINEM BEM (xlsx)          ─► bem_produccion_nacional ► stg_bem_...                         ├► dim_titular / dim_unidad_minera
 MINEM empleo (xlsx)       ─► empleo_minero ──────────► stg_empleo                          ├► mart_titular_anual
 MINEM accidentes (xls)    ─► accidentes_mortales ────► stg_accidentes                      ├► mart_departamento_mensual
 API BCRP (json)           ─► series_bcrp ────────────► stg_series_bcrp ─► int_precio_metal ├► fct_accidentes_mortales
                    ▲                                                                       └► mart_conciliacion_bem
          contratos pandera                                                                      │
          (falla antes de cargar)            28 pruebas de dbt: unicidad, relaciones,             ▼
                                             conciliación con el BEM, privacidad
                                                                                  data/marts/*.parquet ─► Streamlit
 Orquestación: Prefect (reintentos, logs, tareas en paralelo) · Programación: GitHub Actions (mensual)
```

| Capa | Herramienta | Detalle |
|---|---|---|
| Extracción | Python (`requests`, `openpyxl`, `xlrd`, `py7zr`) | Descubre los enlaces vigentes en las páginas de gob.pe (los URLs cambian con cada actualización). Reintentos exponenciales, caché local y descompresión segura (protección contra *zip slip*). |
| Contratos | `pandera` | Valida tipos, rangos y unidades **antes** de escribir bronze. Si el MINEM cambia un formato, el pipeline se detiene con un error claro en vez de cargar datos corruptos. |
| Almacén | DuckDB | Data warehouse en un solo archivo, sin servidor. |
| Transformación | dbt (`dbt-duckdb`) | 16 modelos en capas silver y gold, macros de normalización de nombres y 28 pruebas de datos. |
| Orquestación | Prefect 3 | Extracción en paralelo, reintentos por tarea y dbt en un subproceso. |
| Programación | GitHub Actions | Corre el día 10 de cada mes, ejecuta las pruebas y el pipeline, y publica los marts actualizados en el repositorio. |
| Visualización | Streamlit + Plotly | Lee solo `data/marts/*.parquet`, así que se puede desplegar sin ejecutar el pipeline. |

## Decisiones de ingeniería de datos

- **Sin doble conteo:** el MINEM reporta la misma producción en varias etapas (concentración, fundición y refinación). La refinería de Ilo y la de Cajamarquilla reprocesan concentrado ya contado. Por eso la producción minera usa solo la etapa de concentración, y la decisión está documentada en `int_produccion_mina.sql`.
- **Conciliación con la cifra oficial:** un test de dbt compara la suma por unidad minera con la producción nacional del Boletín Estadístico Minero. El test falla si la diferencia supera 2 %. Entre 2021 y 2024 la diferencia es **0,000 %** en los 8 metales principales. En 2025 llega a 1,3 % porque el archivo por unidad se ajustó después de publicarse el BEM.
- **Privacidad por diseño:** los archivos de accidentes del MINEM incluyen los nombres de las víctimas, pero el extractor **nunca los lee**: solo cuenta víctimas por accidente. Lo garantizan tres controles: un contrato de pandera, un test de dbt (`accidentes_sin_datos_personales`) y una verificación manual. Ninguno de los 851 nombres de la fuente llega a bronze ni a los marts.
- **Enlace entre fuentes:** los accidentes y la producción usan razones sociales escritas de forma distinta ("CIA." / "COMPAÑÍA", "S.A.A." / "SAA", con o sin tildes). La macro `clave_empresa` las normaliza y enlaza entre 86 % y 98 % de las fatalidades de 2021 a 2024 con un titular productor. Un test de dbt avisa si la cobertura baja de 60 %.
- **Unidades homogéneas:** cada cotización se convierte a la unidad en que se reporta la producción (¢US$/lb → US$/t; US$/oz troy → US$/g o US$/kg) antes de valorizar.
- **Idempotencia:** cada fuente se escribe de forma atómica (archivo temporal + reemplazo) y el pipeline completo es reproducible desde cero con un solo comando.

## Capturas

| Ranking de titulares (valor, producción y fatalidades) | Seguridad |
|---|---|
| ![Ranking de titulares](docs/img/titulares.jpg) | ![Fatalidades por año, causa y empleador](docs/img/seguridad.jpg) |

![Calidad de datos: conciliación con el BEM](docs/img/calidad.jpg)

## Cómo ejecutarlo

Requiere Python 3.12 (dbt todavía no es compatible con 3.14).

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m pytest                 # pruebas de los parsers (sin internet)
.\.venv\Scripts\python -m pipeline.flujo          # extracción + dbt build + exportación
.\.venv\Scripts\streamlit run app\dashboard.py    # dashboard
```

Otras opciones:
- `--refrescar` vuelve a descargar todas las fuentes.
- `--solo series_bcrp` procesa una sola fuente.
- Para ver solo el dashboard basta con `requirements-dashboard.txt`, porque los marts ya están versionados en `data/marts/`.

Para documentar el modelo con dbt:

```powershell
.\.venv\Scripts\dbt docs generate --project-dir transform --profiles-dir transform
```

## Estructura

```
pipeline/      Extracción (extractores.py), descarga, contratos pandera, flujo Prefect
transform/     Proyecto dbt: staging/ intermediate/ marts/, macros y pruebas
app/           Dashboard Streamlit
tests/         Pruebas de los parsers con Excel sintéticos
data/marts/    Capa gold exportada (lo único de data/ que se versiona)
.github/       Workflow de actualización mensual
```

## Fuentes

| Dataset | Fuente | Cobertura |
|---|---|---|
| Producción minera metálica por unidad | [MINEM – Producción Minera](https://www.gob.pe/institucion/minem/informes-publicaciones/5472883-produccion-minera) | 2021 – último mes publicado |
| Serie nacional (Tabla 01 del BEM) | [MINEM – Boletín Estadístico Minero](https://www.gob.pe/institucion/minem/colecciones/12125-estadisticas-mineras) | 2000 – 2025 |
| Empleo minero por departamento | [MINEM – Empleo Minero](https://www.gob.pe/institucion/minem/informes-publicaciones/4291678-empleo-minero) | 2020 – último mes publicado |
| Accidentes mortales | [MINEM – Estadísticas de accidentes mortales](https://www.gob.pe/institucion/minem/informes-publicaciones/4646331-estadisticas-de-accidentes-mortales-en-el-sector-minero) | 2006 – 2024 |
| Cotizaciones y tipo de cambio | [BCRP – Series estadísticas](https://estadisticas.bcrp.gob.pe/estadisticas/series/) | mensual |

## Limitaciones

- El **valor de la producción es una estimación**: contenido fino × cotización internacional. No descuenta costos de tratamiento, fletes ni pagables del concentrado, así que no equivale a ventas ni a exportaciones.
- El hierro y el molibdeno no tienen una serie de precio en la API del BCRP, por lo que no se valorizan.
- El MINEM publica los accidentes mortales hasta 2024. Las fatalidades del ranking se muestran solo para los años en que coinciden ambas fuentes.
- Si el MINEM cambia el formato de un archivo, el contrato de datos detiene el pipeline: es intencional. Basta con agregar el nuevo sinónimo de columna en `extractores.py`.
- La actualización automática se probó en GitHub Actions el 2026-12-03 (descarga desde gob.pe y BCRP, pruebas y dbt build completos). Si algún mes gob.pe rechaza la descarga, se puede ejecutar el pipeline localmente y subir `data/marts`.

## Próximos pasos

- Agregar la producción histórica por unidad (2001 – 2020, disponible en 7z).
- Mapa coroplético por departamento.
- Exportaciones mineras (BCRP) para comparar el valor estimado con el valor exportado.

## Licencia

Código bajo licencia [MIT](LICENSE). Los datos provienen de fuentes públicas del Estado peruano (MINEM y BCRP).
