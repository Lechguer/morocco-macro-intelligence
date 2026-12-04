with source as (

    select * from {{ source('raw', 'raw_ippi') }}

),

nettoye as (

    select
        cast(periode || '-01' as date) as mois,

        code_secteur as code_secteur,
        trim(replace(replace(secteur, chr(10), ' '), chr(13), ' ')) as secteur,

        cast(replace(replace(indice, '*', ''), ',', '.') as decimal(10,2)) as indice,
        (indice like '%*%') as est_provisoire,

        cast(replace(variation, ',', '.') as decimal(10,2)) as variation,

        frequence as frequence,

        _source_fichier,
        _periode_publication,
        _date_ingestion

    from source

)

select * from nettoye