select
    make_date(anio::int, mes::int, 1)   as fecha,
    codigo_serie,
    serie,
    unidad,
    valor::double                       as valor
from {{ source('bronze', 'series_bcrp') }}
where valor is not null
