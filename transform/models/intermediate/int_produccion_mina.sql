-- Producción MINERA: solo la etapa de concentración (incluye lixiviación y gravimetría).
-- Las filas de fundición y refinación reprocesan concentrado ya contado: sumarlas
-- duplicaría la producción (p. ej. la refinería de Ilo o Cajamarquilla).
select *
from {{ ref('stg_produccion') }}
where etapa = 'CONCENTRACION'
