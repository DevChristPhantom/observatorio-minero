-- Un titular minero por clave normalizada; se conserva el nombre más reciente.
select
    {{ clave_sustituta(['titular_clave']) }}                        as titular_id,
    titular_clave,
    arg_max(titular, fecha)                                         as titular,
    arg_max(estrato, fecha)                                         as estrato,
    count(distinct unidad_minera)                                   as n_unidades,
    min(fecha)                                                      as primera_fecha,
    max(fecha)                                                      as ultima_fecha
from {{ ref('stg_produccion') }}
group by titular_clave
