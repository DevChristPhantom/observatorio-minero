-- Producción mensual tipada y normalizada. Una fila por mes, unidad, mineral, etapa y proceso.
with fuente as (
    select * from {{ source('bronze', 'produccion_minera') }}
)

select
    make_date(anio::int, mes::int, 1)                       as fecha,
    anio::int                                               as anio,
    mes::int                                                as mes,
    lower({{ clave_texto('mineral') }})                     as mineral,
    -- "TMF" / "Grs.f." / "GR. FINOS" / "g FINOS" / "Kg.f." / "KG. FINOS"...
    case
        when upper(trim(unidad_medida)) = 'TMF'     then 't'
        when upper(trim(unidad_medida)) like 'G%'   then 'g'
        when upper(trim(unidad_medida)) like 'KG%'  then 'kg'
    end                                                     as unidad,
    {{ clave_texto('etapa') }}                              as etapa,
    {{ clave_texto('proceso') }}                            as proceso,
    {{ clave_texto('estrato') }}                            as estrato,
    trim(titular)                                           as titular,
    {{ clave_empresa('titular') }}                          as titular_clave,
    trim(unidad_minera)                                     as unidad_minera,
    upper(trim(departamento))                               as departamento,
    {{ clave_texto('departamento') }}                       as departamento_clave,
    upper(trim(provincia))                                  as provincia,
    upper(trim(distrito))                                   as distrito,
    cantidad::double                                        as cantidad,
    _archivo_origen
from fuente
where cantidad is not null
