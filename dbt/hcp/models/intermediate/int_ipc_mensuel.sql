-- NB : lit directement raw_ipc (et non stg_ipc) car le stg_ipc actuel filtre
-- la ligne "Ensemble". A basculer sur stg_ipc quand ce filtre sera retire.

-- IPC national mensuel : une seule valeur par mois, exploitable comme serie temporelle.
--
-- Source : stg_ipc, filtre sur la ligne "Ensemble" (IPC global, toutes divisions
-- et villes confondues). Exclut les periodes annuelles (Annee-XXXX).
--
-- Les lignes "Ensemble" arrivent en double, issues de deux tableaux du bulletin :
--   - tableau mensuel  [mois M-1, mois M, Var.%]           -> variation sur un mois
--   - tableau cumule   [M an N-1, M an N, Var.%, cumuls...] -> variation sur un an
-- Le parseur range les deux dans variation_mensuelle ; la ligne du tableau
-- cumule se reconnait a son indice_moyen_5_mois renseigne. On les fusionne par
-- mois en prenant chaque variation dans la bonne ligne (un max() sur les deux
-- melangeait variation mensuelle et annuelle).
-- En janvier, le bulletin n'a que le tableau cumule, qui couvre un seul mois :
-- sa variation est alors la variation mensuelle (pas de variation annuelle).
--
-- La periode source est en francais ("Aout-2020") : on la convertit en date
-- au 1er du mois pour pouvoir joindre avec int_ippi_mensuel.
--
-- NOTE : couche relative a l'indicateur IPC (perimetre du collegue). Ecrite pour
-- debloquer mart_lag, a valider/reprendre par le proprietaire de l'IPC.

with ensemble as (

    select
        periode,
        try_cast(replace(indice, ',', '.') as double)              as indice,
        try_cast(replace(variation_mensuelle, ',', '.') as double) as variation_mensuelle,
        nullif(trim(indice_moyen_5_mois), '') is not null
            and periode not like 'Janvier%'                        as ligne_cumul
    from {{ source('raw', 'raw_ipc') }}
    where lower(trim(division)) = 'ensemble'
      and periode not like 'Année%'

),

-- mapping mois francais -> numero, pour construire une date
converti as (

    select
        periode,
        indice,
        variation_mensuelle,
        ligne_cumul,
        case split_part(periode, '-', 1)
            when 'Janvier'   then '01'
            when 'Février'   then '02'
            when 'Mars'      then '03'
            when 'Avril'     then '04'
            when 'Mai'       then '05'
            when 'Juin'      then '06'
            when 'Juillet'   then '07'
            when 'Août'      then '08'
            when 'Septembre' then '09'
            when 'Octobre'   then '10'
            when 'Novembre'  then '11'
            when 'Décembre'  then '12'
        end as mois_num,
        split_part(periode, '-', 2) as annee
    from ensemble

),

mensuel as (

    select
        cast(annee || '-' || mois_num || '-01' as date) as mois,
        max(indice)              as indice_ipc,
        max(variation_mensuelle) filter (where not ligne_cumul) as variation_ipc_mensuelle,
        max(variation_mensuelle) filter (where ligne_cumul)     as variation_ipc_annuelle
    from converti
    where mois_num is not null
    group by 1
    having cast(annee || '-' || mois_num || '-01' as date) >= date '2020-04-01'

)

select * from mensuel
order by mois