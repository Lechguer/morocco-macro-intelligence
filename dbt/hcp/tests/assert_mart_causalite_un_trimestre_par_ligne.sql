-- Le full outer join entre IPC, IPPI, IPI et ICE ne doit produire
-- qu'une seule ligne par (annee, trimestre). Renvoie les doublons.
select annee, trimestre, count(*) as n
from {{ ref('mart_causalite') }}
group by annee, trimestre
having count(*) > 1
