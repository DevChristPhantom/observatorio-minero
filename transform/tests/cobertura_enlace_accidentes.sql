-- Aviso: menos del 60 % de las fatalidades 2021+ se pudo enlazar con un titular productor.
{{ config(severity='warn') }}
select anio, sum(victimas) filter (where titular_enlazado) / sum(victimas) as cobertura
from {{ ref('fct_accidentes_mortales') }}
where anio >= 2021
group by anio
having sum(victimas) filter (where titular_enlazado) / sum(victimas) < 0.6
