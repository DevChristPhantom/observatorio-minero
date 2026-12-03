-- Garantía de privacidad: ninguna tabla de accidentes expone columnas con nombres de personas.
select table_schema, table_name, column_name
from information_schema.columns
where table_name ilike '%accidente%'
  and (column_name ilike '%victima%' and column_name <> 'victimas'
       or column_name ilike '%nombre%' or column_name ilike '%dni%')
