-- dbt/models/staging/stg_ipi.sql
WITH source AS (
    SELECT * FROM {{ source('raw', 'raw_ipi') }}
)

SELECT
    -- Métadonnées
    _row_id,
    _source_url,
    _source_fichier,
    _hash_fichier,
    _periode_publication,
    _date_ingestion,

    -- Données nettoyées
    periode,
    secteur,

    -- Nettoyage des valeurs
    TRY_CAST(REPLACE(indice, ',', '.') AS DOUBLE) AS indice,
    TRY_CAST(REPLACE(variation, ',', '.') AS DOUBLE) AS variation

FROM source
WHERE 
    secteur NOT LIKE 'Secteur%'
    AND secteur NOT LIKE 'Indice%'
    AND secteur IS NOT NULL
    AND secteur != ''