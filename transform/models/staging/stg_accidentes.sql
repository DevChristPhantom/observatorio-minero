-- Accidentes mortales: una fila por accidente. No contiene datos personales.
select
    {{ clave_sustituta(['anio', 'n_accidente']) }}   as accidente_id,
    anio::int                                       as anio,
    n_accidente::int                                as n_accidente,
    fecha_accidente::date                           as fecha_accidente,
    trim(titular)                                   as titular,
    {{ clave_empresa('titular') }}                  as titular_clave,
    trim(concesion_uea)                             as concesion_uea,
    -- Las categorías cambiaron de nombre con los años ("Empresa Especializada de
    -- contratistas mineros", "EMPR.CTTA. MINERA"...). Lo que no es un tipo de empresa
    -- (en 2008 hay filas con la causa desplazada a esta columna) queda como nulo.
    case
        when {{ clave_texto('tipo_empresa') }} like '%TITULAR%'      then 'Titular minero'
        when {{ clave_texto('tipo_empresa') }} like '%CONTRATISTA%'
          or {{ clave_texto('tipo_empresa') }} like '%CTTA%'         then 'Contratista minero'
        when {{ clave_texto('tipo_empresa') }} like '%CONEXA%'       then 'Empresa conexa'
    end                                             as tipo_empresa,
    upper(trim(tipo_accidente))                     as tipo_accidente,
    victimas::int                                   as victimas
from {{ source('bronze', 'accidentes_mortales') }}
