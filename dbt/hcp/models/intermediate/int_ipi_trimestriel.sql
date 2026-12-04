{{ config(materialized='view') }}

with ipi as (

    select
        periode,
        secteur,
        indice,
        variation
    from {{ ref('stg_ipi') }}

),

national as (

    select
        periode,
        avg(indice) as indice_ipi,
        avg(variation) as variation_ipi
    from ipi
    group by periode

)

select
    periode,
    cast(substring(periode, 2, 1) as integer) as trimestre,
    cast(substring(periode, 4, 4) as integer) as annee,
    indice_ipi,
    variation_ipi
from national
order by annee, trimestre