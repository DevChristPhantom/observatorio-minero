select
    make_date(anio::int, mes::int, 1)       as fecha,
    anio::int                               as anio,
    mes::int                                as mes,
    upper(trim(departamento))               as departamento,
    {{ clave_texto('departamento') }}       as departamento_clave,
    trabajadores::double                    as trabajadores
from {{ source('bronze', 'empleo_minero') }}
