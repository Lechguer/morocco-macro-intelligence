{{ config(materialized='view') }}

with source as (

    select *
    from {{ source('raw', 'raw_ice') }}

),

casted as (

    select
        cast(substring(periode, 1, 4) as integer) as annee,
        cast(substring(periode, 6, 1) as integer) as trimestre,
        periode as periode_label,
        flux,
        type_indice,
        groupement,
        try_cast(indice as decimal(10, 2)) as indice

    from source

)

select
    annee,
    trimestre,
    periode_label,
    flux,
    type_indice,
    groupement,
    indice,
    (indice - lag(indice) over (
        partition by flux, groupement
        order by annee, trimestre
    )) / lag(indice) over (
        partition by flux, groupement
        order by annee, trimestre
    ) * 100 as variation

from casted