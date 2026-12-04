{{ config(materialized='view') }}

with ipc_national as (

    select
        periode,
        division,
        indice,
        variation_mensuelle,
        variation_annuelle,
        indice_moyen_5_mois,
        variation_moyenne_5_mois
    from {{ ref('stg_ipc') }}
    where ville = ''

),

fusionne as (

    select
        periode,
        division,
        max(indice) as indice,
        -- deux lignes par division : tableau mensuel (variation sur un mois) et
        -- tableau cumule (indice_moyen_5_mois renseigne, variation sur un an).
        -- En janvier seul le tableau cumule existe et couvre un mois : variation mensuelle.
        max(variation_mensuelle) filter (where indice_moyen_5_mois is null or periode like 'Janvier%') as variation_mensuelle,
        coalesce(max(variation_annuelle),
                 max(variation_mensuelle) filter (where indice_moyen_5_mois is not null and periode not like 'Janvier%')) as variation_annuelle,
        max(indice_moyen_5_mois) as indice_moyen_5_mois,
        max(variation_moyenne_5_mois) as variation_moyenne_5_mois
    from ipc_national
    group by periode, division

),

mensuel_only as (

    select *
    from fusionne
    where periode not like 'Ann%'

),

avec_mois_numero as (

    select
        *,
        split_part(periode, '-', 1) as nom_mois,
        split_part(periode, '-', 2) as annee_texte,
        case split_part(periode, '-', 1)
            when 'Janvier' then 1
            when 'Février' then 2
            when 'Mars' then 3
            when 'Avril' then 4
            when 'Mai' then 5
            when 'Juin' then 6
            when 'Juillet' then 7
            when 'Août' then 8
            when 'Septembre' then 9
            when 'Octobre' then 10
            when 'Novembre' then 11
            when 'Décembre' then 12
        end as mois_numero
    from mensuel_only

),

final as (

    select
        make_date(cast(annee_texte as integer), mois_numero, 1) as mois,
        avg(indice) as indice_national,
        avg(variation_mensuelle) as variation_mensuelle_nationale
    from avec_mois_numero
    where mois_numero is not null
    group by 1

)

select *
from final
order by mois