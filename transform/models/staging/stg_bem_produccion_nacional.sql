-- Serie nacional oficial (BEM, Tabla 01). Sirve de referencia para conciliar.
select
    anio::int                                   as anio,
    lower({{ clave_texto('mineral') }})          as mineral,
    case
        when unidad_medida ilike 'g%'  then 'g'
        when unidad_medida ilike 'kg%' then 'kg'
        else 't'
    end                                         as unidad,
    cantidad::double                            as cantidad,
    preliminar::boolean                         as preliminar
from {{ source('bronze', 'bem_produccion_nacional') }}
where cantidad is not null
