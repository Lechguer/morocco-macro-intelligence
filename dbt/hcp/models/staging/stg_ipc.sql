-- dbt/models/staging/stg_ipc.sql
WITH source AS (
    SELECT * FROM {{ source('raw', 'raw_ipc') }}
),

-- 🔥 Nettoyage des libellés
cleaned AS (
    SELECT
        _row_id,
        _source_url,
        _source_fichier,
        _hash_fichier,
        _periode_publication,
        _date_ingestion,
        periode,
        
        -- 🔥 Nettoyage des divisions
        CASE 
            -- Standardiser les tirets
            WHEN division LIKE '%–%' THEN REPLACE(division, '–', '-')
            -- Supprimer "gaz" dans la division 04 (pour uniformiser)
            WHEN division LIKE '04 - Logements, eau, électricité, gaz et autres combustibles' 
                THEN '04 - Logements, eau, électricité et autres combustibles'
            ELSE division
        END AS division_clean,
        
        -- 🔥 Normaliser les noms de villes
        CASE 
            WHEN ville = 'Al-Hoceima' THEN 'Al Hoceima'
            WHEN ville = 'Al-hoceima' THEN 'Al Hoceima'
            WHEN ville = 'Dakhla' THEN 'Dakhla'
            ELSE ville
        END AS ville_clean,
        
        -- 🔥 Nettoyage des valeurs
        TRY_CAST(REPLACE(indice, ',', '.') AS DOUBLE) AS indice,
        TRY_CAST(REPLACE(variation_mensuelle, ',', '.') AS DOUBLE) AS variation_mensuelle,
        TRY_CAST(REPLACE(variation_annuelle, ',', '.') AS DOUBLE) AS variation_annuelle,
        TRY_CAST(REPLACE(indice_moyen_5_mois, ',', '.') AS DOUBLE) AS indice_moyen_5_mois,
        TRY_CAST(REPLACE(variation_moyenne_5_mois, ',', '.') AS DOUBLE) AS variation_moyenne_5_mois,
        
        -- 🔥 Déduplication : garder UNE ligne par période pour 'Ensemble'
        ROW_NUMBER() OVER (
            PARTITION BY periode, 
                CASE WHEN division = 'Ensemble' THEN 'Ensemble' ELSE division END,
                CASE WHEN ville = '' THEN '' ELSE ville END
            ORDER BY _row_id
        ) AS rn
        
    FROM source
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
    division_clean AS division,
    ville_clean AS ville,
    
    -- 🔥 Niveau : ensemble / division / ville
    CASE 
        WHEN division_clean = 'Ensemble' THEN 'ensemble'
        WHEN COALESCE(TRIM(ville_clean), '') != '' THEN 'ville'
        ELSE 'division'
    END AS niveau,

    -- 🔥 Type de fichier
    CASE 
        WHEN _periode_publication LIKE 'Année-%' THEN 'annuel'
        ELSE 'mensuel'
    END AS type_fichier,

    -- 🔥 Année et mois
    TRY_CAST(
        RIGHT(_periode_publication, 4)
        AS INTEGER
    ) AS annee,
    CASE 
        WHEN _periode_publication LIKE 'Année-%' THEN NULL
        ELSE SPLIT_PART(_periode_publication, '-', 1)
    END AS mois,

    -- Valeurs nettoyées
    indice,
    variation_mensuelle,
    variation_annuelle,
    indice_moyen_5_mois,
    variation_moyenne_5_mois

FROM cleaned
WHERE
    -- Exclure les lignes vides
    NOT (
        COALESCE(TRIM(division_clean), '') = ''
        AND
        COALESCE(TRIM(ville_clean), '') = ''
    )
    -- 🔥 Exclure les doublons de 'Ensemble' (garder seulement rn = 1)
    AND (
        division_clean != 'Ensemble'
        OR (division_clean = 'Ensemble' AND rn = 1)
    )
    -- 🔥 Exclure les en-têtes
    AND NOT (
        LOWER(TRIM(division_clean)) IN ('divisions de produits', 'villes', 'divisions')
        AND
        COALESCE(TRIM(ville_clean), '') = ''
    )
    -- 🔥 Exclure les lignes "Source"
    AND NOT (
        LOWER(TRIM(division_clean)) LIKE 'source%'
        AND
        COALESCE(TRIM(ville_clean), '') = ''
    )