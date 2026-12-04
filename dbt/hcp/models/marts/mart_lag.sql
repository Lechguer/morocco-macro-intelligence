-- MART LAG : decalage temporel IPPI -> IPC
--
-- Objectif : mesurer de combien de mois une variation des prix a la production
-- se repercute sur les prix a la consommation.
--
-- Seul couple d'indicateurs mensuels du projet -> le seul ou un test de
-- causalite de Granger est statistiquement valide.
--
-- Sources : int_ippi_mensuel (IPPI) et int_ipc_mensuel (IPC national).
-- Jointure sur les mois communs aux deux series (inner join).
--
-- Ce modele NE calcule PAS le test de Granger : il prepare la table qui le
-- rendra possible (IPC face a l'IPPI et a ses versions decalees de 1 a 6 mois).
--
-- IMPORTANT : les decalages sont calcules sur la serie IPPI COMPLETE, AVANT la
-- jointure avec l'IPC. L'IPC ayant des mois manquants, decaler apres la jointure
-- ferait porter le "lag" sur la ligne precedente du lot (et non sur le mois
-- calendaire precedent) -> lags mal dates. On decale donc en amont : "lag k"
-- vaut alors exactement k mois calendaires, et NULL si le mois n'existe pas.
with ippi as (
    select
        mois,
        indice_ippi,
        variation_ippi
    from {{ ref('int_ippi_mensuel') }}
),
ippi_decale as (
    -- decalages sur la serie IPPI complete : "lag k" = k mois calendaires
    select
        mois,
        indice_ippi,
        variation_ippi,
        lag(indice_ippi, 1) over (order by mois) as ippi_lag_1,
        lag(indice_ippi, 2) over (order by mois) as ippi_lag_2,
        lag(indice_ippi, 3) over (order by mois) as ippi_lag_3,
        lag(indice_ippi, 4) over (order by mois) as ippi_lag_4,
        lag(indice_ippi, 5) over (order by mois) as ippi_lag_5,
        lag(indice_ippi, 6) over (order by mois) as ippi_lag_6,
        -- variations decalees (souvent plus pertinentes que les niveaux
        -- pour un test de causalite : series stationnaires)
        lag(variation_ippi, 1) over (order by mois) as var_ippi_lag_1,
        lag(variation_ippi, 2) over (order by mois) as var_ippi_lag_2,
        lag(variation_ippi, 3) over (order by mois) as var_ippi_lag_3,
        lag(variation_ippi, 4) over (order by mois) as var_ippi_lag_4,
        lag(variation_ippi, 5) over (order by mois) as var_ippi_lag_5,
        lag(variation_ippi, 6) over (order by mois) as var_ippi_lag_6
    from ippi
),
ipc as (
    select
        mois,
        indice_ipc,
        variation_ipc_mensuelle as variation_ipc
    from {{ ref('int_ipc_mensuel') }}
),
aligne as (
    select
        ipc.mois,
        -- serie cible : prix a la consommation
        ipc.indice_ipc,
        ipc.variation_ipc,
        -- serie explicative : prix a la production, au meme mois
        ippi_decale.indice_ippi,
        ippi_decale.variation_ippi,
        -- IPPI decale de n mois calendaires (n = 1 a 6)
        ippi_decale.ippi_lag_1,
        ippi_decale.ippi_lag_2,
        ippi_decale.ippi_lag_3,
        ippi_decale.ippi_lag_4,
        ippi_decale.ippi_lag_5,
        ippi_decale.ippi_lag_6,
        -- variations decalees
        ippi_decale.var_ippi_lag_1,
        ippi_decale.var_ippi_lag_2,
        ippi_decale.var_ippi_lag_3,
        ippi_decale.var_ippi_lag_4,
        ippi_decale.var_ippi_lag_5,
        ippi_decale.var_ippi_lag_6
    from ipc
    inner join ippi_decale on ipc.mois = ippi_decale.mois
)
select * from aligne
order by mois