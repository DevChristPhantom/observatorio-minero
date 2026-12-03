select
    p.fecha,
    p.mineral,
    p.cotizacion,
    p.unidad_cotizacion,
    p.precio_usd_por_unidad,
    p.unidad,
    tc.valor as tipo_cambio_pen_usd
from {{ ref('int_precio_metal_mensual') }} p
left join {{ ref('stg_series_bcrp') }} tc
    on tc.fecha = p.fecha and tc.serie = 'tipo_cambio'
