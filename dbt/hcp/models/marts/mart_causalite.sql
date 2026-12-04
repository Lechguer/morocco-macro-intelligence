{{ config(materialized='table') }}

-- =====================================================================
-- MART_CAUSALITE
-- Compare IPC, IPPI, IPI et ICE au trimestre pour analyser la causalite
-- entre indicateurs. IPC/IPPI sont mensuels a la source : ils sont
-- agreges au trimestre (moyenne) pour rejoindre IPI/ICE, trimestriels.
-- =====================================================================

with ipc_trimestriel as (

    select
        extract(year from mois) as annee,
        ceil(extract(month from mois) / 3.0)::integer as trimestre,
        avg(indice_national) as indice_ipc,
        avg(variation_mensuelle_nationale) as variation_ipc
    from {{ ref('int_ipc_national') }}
    group by 1, 2

),

ippi_trimestriel as (

    select
        extract(year from mois) as annee,
        ceil(extract(month from mois) / 3.0)::integer as trimestre,
        avg(indice_ippi) as indice_ippi,
        avg(variation_ippi) as variation_ippi
    from {{ ref('int_ippi_mensuel') }}
    group by 1, 2

),

ipi as (

    select
        annee,
        trimestre,
        indice_ipi,
        variation_ipi
    from {{ ref('int_ipi_trimestriel') }}

),

ice as (

    select
        annee,
        trimestre,
        indice as indice_ice,
        variation as variation_ice
    from {{ ref('stg_ice') }}
    where groupement = 'ice_global' and flux = 'exportation'

)

select
    coalesce(ipc.annee, ippi.annee, ipi.annee, ice.annee) as annee,
    coalesce(ipc.trimestre, ippi.trimestre, ipi.trimestre, ice.trimestre) as trimestre,
    ipc.indice_ipc,
    ipc.variation_ipc,
    ippi.indice_ippi,
    ippi.variation_ippi,
    ipi.indice_ipi,
    ipi.variation_ipi,
    ice.indice_ice,
    ice.variation_ice

from ipc_trimestriel ipc
full outer join ippi_trimestriel ippi
    on ipc.annee = ippi.annee and ipc.trimestre = ippi.trimestre
full outer join ipi
    on coalesce(ipc.annee, ippi.annee) = ipi.annee
    and coalesce(ipc.trimestre, ippi.trimestre) = ipi.trimestre
full outer join ice
    on coalesce(ipc.annee, ippi.annee, ipi.annee) = ice.annee
    and coalesce(ipc.trimestre, ippi.trimestre, ipi.trimestre) = ice.trimestre

order by annee, trimestre