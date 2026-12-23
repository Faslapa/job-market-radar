-- a job's minimum salary can never be higher than its maximum
select job_key, salary_min_eur, salary_max_eur
from {{ ref('jobs') }}
where salary_min_eur > salary_max_eur
