-- Falla si, en un año completo, la producción sumada por unidad minera se aleja
-- más de 2 % de la cifra nacional oficial del BEM para los metales principales.
{{ config(severity='error') }}
select *
from {{ ref('mart_conciliacion_bem') }}
where meses = 12
  and cantidad_bem is not null
  and mineral in ('cobre', 'oro', 'plata', 'zinc', 'plomo', 'molibdeno', 'estano', 'hierro')
  and abs(diferencia_pct) > 0.02
