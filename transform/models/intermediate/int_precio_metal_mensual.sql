-- Precio de cada metal expresado en US$ por la misma unidad en que el MINEM
-- reporta su producción (t, g o kg de contenido fino).
{% set lb_por_t = 2204.62262 %}
{% set g_por_oz = 31.1034768 %}

with precios as (
    select * from {{ ref('stg_series_bcrp') }}
    where serie <> 'tipo_cambio'
)

select
    fecha,
    serie                                   as mineral,
    case when serie in ('oro') then 'g'
         when serie in ('plata') then 'kg'
         else 't' end                       as unidad,
    case
        when unidad = '¢US$/lb'     then valor / 100 * {{ lb_por_t }}
        when serie = 'oro'          then valor / {{ g_por_oz }}
        when serie = 'plata'        then valor * 1000 / {{ g_por_oz }}
    end                                     as precio_usd_por_unidad,
    valor                                   as cotizacion,
    unidad                                  as unidad_cotizacion
from precios
