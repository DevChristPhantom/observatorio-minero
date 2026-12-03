select
    {{ clave_sustituta(['titular_clave', 'unidad_minera', 'departamento_clave', 'provincia', 'distrito']) }} as unidad_minera_id,
    {{ clave_sustituta(['titular_clave']) }}                        as titular_id,
    unidad_minera,
    arg_max(titular, fecha)                                         as titular,
    departamento,
    departamento_clave,
    provincia,
    distrito,
    arg_max(estrato, fecha)                                         as estrato,
    list(distinct mineral order by mineral)                         as minerales,
    min(fecha)                                                      as primera_fecha,
    max(fecha)                                                      as ultima_fecha
from {{ ref('stg_produccion') }}
group by titular_clave, unidad_minera, departamento, departamento_clave, provincia, distrito
