-- Accidentes mortales enlazados al titular de la producción cuando el nombre coincide.
select
    a.*,
    t.titular_id,
    t.titular_id is not null as titular_enlazado
from {{ ref('stg_accidentes') }} a
left join {{ ref('dim_titular') }} t using (titular_clave)
