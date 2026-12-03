-- Valor de la producción y empleo minero por departamento y mes.
with prod as (
    select fecha, departamento_clave,
           arg_max(departamento, cantidad)  as departamento,
           sum(valor_usd_estimado)          as valor_usd_estimado,
           sum(cantidad) filter (where mineral = 'cobre') as cobre_t,
           sum(cantidad) filter (where mineral = 'oro')   as oro_g
    from {{ ref('fct_produccion_mensual') }}
    group by fecha, departamento_clave
),

empleo as (
    select fecha, departamento_clave, arg_max(departamento, trabajadores) as departamento, sum(trabajadores) as trabajadores
    from {{ ref('stg_empleo') }}
    group by fecha, departamento_clave
)

select
    coalesce(p.fecha, e.fecha)                              as fecha,
    year(coalesce(p.fecha, e.fecha))                        as anio,
    coalesce(p.departamento_clave, e.departamento_clave)    as departamento_clave,
    coalesce(e.departamento, p.departamento)                as departamento,
    p.valor_usd_estimado,
    p.cobre_t,
    p.oro_g,
    e.trabajadores,
    p.valor_usd_estimado / nullif(e.trabajadores, 0)        as valor_usd_por_trabajador
from prod p
full outer join empleo e
    on e.fecha = p.fecha and e.departamento_clave = p.departamento_clave
