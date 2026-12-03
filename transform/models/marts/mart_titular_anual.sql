-- Ranking anual de titulares: valor estimado, producción de los metales principales
-- y fatalidades (solo años con ambas fuentes).
with prod as (
    select
        anio, titular_id,
        sum(valor_usd_estimado)                                         as valor_usd_estimado,
        sum(cantidad) filter (where mineral = 'cobre')                  as cobre_t,
        sum(cantidad) filter (where mineral = 'oro') / 31.1034768       as oro_oz,
        sum(cantidad) filter (where mineral = 'plata') * 1000 / 31.1034768 as plata_oz,
        sum(cantidad) filter (where mineral = 'zinc')                   as zinc_t,
        count(distinct unidad_minera_id)                                as n_unidades,
        count(distinct mes)                                             as meses_reportados
    from {{ ref('fct_produccion_mensual') }}
    group by anio, titular_id
),

acc as (
    select anio, titular_id, count(*) as accidentes_mortales, sum(victimas) as fatalidades
    from {{ ref('fct_accidentes_mortales') }}
    where titular_enlazado
    group by anio, titular_id
),

anios_accidentes as (
    select distinct anio from {{ ref('stg_accidentes') }}
)

select
    p.anio,
    p.titular_id,
    t.titular,
    t.estrato,
    p.valor_usd_estimado,
    p.valor_usd_estimado / sum(p.valor_usd_estimado) over (partition by p.anio) as participacion_valor,
    rank() over (partition by p.anio order by p.valor_usd_estimado desc nulls last) as ranking_valor,
    p.cobre_t, p.oro_oz, p.plata_oz, p.zinc_t,
    p.n_unidades,
    p.meses_reportados,
    case when aa.anio is not null then coalesce(a.fatalidades, 0) end as fatalidades,
    case when aa.anio is not null then coalesce(a.accidentes_mortales, 0) end as accidentes_mortales,
    case when aa.anio is not null and p.valor_usd_estimado > 0
         then coalesce(a.fatalidades, 0) / (p.valor_usd_estimado / 1e9) end as fatalidades_por_mil_millones_usd
from prod p
join {{ ref('dim_titular') }} t using (titular_id)
left join acc a using (anio, titular_id)
left join anios_accidentes aa on aa.anio = p.anio
