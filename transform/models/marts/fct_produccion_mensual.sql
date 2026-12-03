-- Hecho principal: producción minera mensual por unidad y mineral, valorizada
-- con la cotización internacional del mes (estimación: no descuenta costos de
-- tratamiento, fletes ni pagables del concentrado).
with produccion as (
    select
        fecha, anio, mes, mineral, unidad, proceso, estrato,
        {{ clave_sustituta(['titular_clave', 'unidad_minera', 'departamento_clave', 'provincia', 'distrito']) }} as unidad_minera_id,
        {{ clave_sustituta(['titular_clave']) }} as titular_id,
        departamento,
        departamento_clave,
        sum(cantidad) as cantidad
    from {{ ref('int_produccion_mina') }}
    group by all
)

select
    {{ clave_sustituta(['p.fecha', 'p.unidad_minera_id', 'p.mineral', 'p.proceso', 'p.estrato']) }} as produccion_id,
    p.*,
    pr.precio_usd_por_unidad,
    p.cantidad * pr.precio_usd_por_unidad       as valor_usd_estimado
from produccion p
left join {{ ref('int_precio_metal_mensual') }} pr
    on pr.fecha = p.fecha and pr.mineral = p.mineral and pr.unidad = p.unidad
