-- Serie histórica nacional (2000 en adelante) para las tendencias de largo plazo.
select anio, mineral, unidad, cantidad, preliminar
from {{ ref('stg_bem_produccion_nacional') }}
