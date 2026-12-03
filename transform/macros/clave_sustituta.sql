{# Clave sustituta estable: md5 de las columnas concatenadas (equivale a dbt_utils.generate_surrogate_key). #}
{% macro clave_sustituta(columnas) -%}
    md5(concat_ws('|', {% for c in columnas %}coalesce(cast({{ c }} as varchar), '∅'){% if not loop.last %}, {% endif %}{% endfor %}))
{%- endmacro %}
