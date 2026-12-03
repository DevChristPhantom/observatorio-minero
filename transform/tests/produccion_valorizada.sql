-- Todo metal con cotización en el BCRP debe quedar valorizado en cada mes.
select f.*
from {{ ref('fct_produccion_mensual') }} f
where f.mineral in ('cobre', 'oro', 'plata', 'zinc', 'plomo', 'estano')
  and f.valor_usd_estimado is null
