-- IPPI agrege au mois : une seule valeur par mois, exploitable comme serie temporelle.
--
-- CHOIX PROVISOIRE : on retient la section C (Industries manufacturieres) comme
-- proxy de l'IPPI global. La source ne contient aucune ligne "ensemble" ; seules
-- 4 sections chapeau existent (B extractives, C manufacturieres, D electricite,
-- E eau). C est la plus pertinente pour le lien avec les prix a la consommation.
-- A revoir si le HCP fournit les ponderations officielles des sections.

with staging as (

    select * from {{ ref('stg_ippi') }}

),

mensuel as (

    select
        mois,
        indice          as indice_ippi,
        variation       as variation_ippi,
        est_provisoire

    from staging
    where code_secteur = 'C'

)

select * from mensuel
order by mois