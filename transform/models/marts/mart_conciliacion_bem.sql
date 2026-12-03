-- Control de calidad: la suma por unidad minera debe coincidir con la cifra
-- nacional oficial del Boletín Estadístico Minero (BEM).
with calculado as (
    select anio, mineral, unidad, sum(cantidad) as cantidad_calculada, count(distinct mes) as meses
    from {{ ref('int_produccion_mina') }}
    group by anio, mineral, unidad
)

select
    c.anio,
    c.mineral,
    c.unidad,
    c.meses,
    c.cantidad_calculada,
    b.cantidad                                              as cantidad_bem,
    b.preliminar                                            as bem_preliminar,
    (c.cantidad_calculada - b.cantidad) / nullif(b.cantidad, 0) as diferencia_pct
from calculado c
left join {{ ref('stg_bem_produccion_nacional') }} b
    on b.anio = c.anio and b.mineral = c.mineral
