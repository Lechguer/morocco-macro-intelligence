
-- dbt/models/marts/mart_inflation.sql
WITH ipc AS (
    SELECT * FROM {{ ref('stg_ipc') }}
),

-- 🔥 Calcul de l'inflation par année (pour "Ensemble")
inflation_annuelle AS (
    SELECT 
        annee,
        AVG(indice) AS indice_moyen_annuel,
        LAG(AVG(indice)) OVER (ORDER BY annee) AS indice_annee_precedente
    FROM ipc
    WHERE niveau = 'ensemble'
      AND annee IS NOT NULL
    GROUP BY annee
),

-- 🔥 Ajout de l'inflation aux données
ipc_with_inflation AS (
    SELECT 
        i.*,
        ia.indice_moyen_annuel,
        ia.indice_annee_precedente,
        CASE 
            WHEN ia.indice_annee_precedente IS NOT NULL 
            THEN ((ia.indice_moyen_annuel - ia.indice_annee_precedente) / ia.indice_annee_precedente) * 100
            ELSE NULL 
        END AS inflation_annuelle_calculee
    FROM ipc i
    LEFT JOIN inflation_annuelle ia ON i.annee = ia.annee
)

SELECT
    -- Métadonnées
    periode,
    annee,
    mois,
    
    -- Dimensions
    division,
    ville,
    niveau,
    
    -- Indicateurs
    indice,
    variation_mensuelle,
    variation_annuelle,
    indice_moyen_5_mois,
    variation_moyenne_5_mois,
    
    -- 🔥 Inflation calculée
    inflation_annuelle_calculee,
    
    -- 🔥 Classification du régime d'inflation (basée sur l'inflation calculée)
    CASE 
        WHEN inflation_annuelle_calculee IS NULL THEN 'Non disponible'
        WHEN inflation_annuelle_calculee > 5 THEN 'Inflation très élevée'
        WHEN inflation_annuelle_calculee > 2 THEN 'Inflation élevée'
        WHEN inflation_annuelle_calculee > 1 THEN 'Inflation modérée'
        WHEN inflation_annuelle_calculee >= 0 THEN 'Inflation faible'
        ELSE 'Déflation'
    END AS regime_inflation,
    
    -- 🔥 Type de donnée (amélioré)
    CASE 
        WHEN niveau = 'ensemble' THEN 'National (global)'
        WHEN niveau = 'ville' THEN 'Ville'
        WHEN niveau = 'division' THEN 'Division'
        ELSE 'Autre'
    END AS type_donnee,
    
    -- 🔥 Indicateur de qualité
    CASE 
        WHEN indice IS NULL THEN 'Donnée manquante'
        WHEN indice < 0 THEN 'Indice négatif (erreur)'
        WHEN indice > 0 AND variation_mensuelle IS NULL THEN 'Indice sans variation'
        ELSE 'Donnée valide'
    END AS qualite_donnee

FROM ipc_with_inflation
WHERE niveau IN ('ensemble', 'division', 'ville')
