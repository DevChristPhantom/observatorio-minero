{# Clave de texto: mayúsculas, sin tildes ni signos, espacios simples. #}
{% macro clave_texto(col) -%}
    trim(regexp_replace(regexp_replace(upper(strip_accents(trim({{ col }}))), '[^A-Z0-9 ]', ' ', 'g'), '\s+', ' ', 'g'))
{%- endmacro %}

{# Clave de razón social para cruzar fuentes: quita la forma societaria
   (S.A.A., S.A.C., S.R.L., "SUCURSAL DEL PERU"...) y unifica CIA/COMPANIA. #}
{% macro clave_empresa(col) -%}
    trim(regexp_replace(
        regexp_replace(
            regexp_replace(
                {{ clave_texto(col) }},
                '\bCIA\b', 'COMPANIA', 'g'),
            '\b(SOCIEDAD ANONIMA (ABIERTA|CERRADA)|SOCIEDAD ANONIMA|SOCIEDAD COMERCIAL DE RESPONSABILIDAD LIMITADA|EMPRESA INDIVIDUAL DE RESPONSABILIDAD LIMITADA|SUCURSAL DEL PERU|S A A|S A C|S A|S R L|E I R L|SAA|SAC|SRL|EIRL)\b',
            ' ', 'g'),
        '\s+', ' ', 'g'))
{%- endmacro %}
