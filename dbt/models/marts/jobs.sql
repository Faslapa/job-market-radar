with all_jobs as (
    -- both staging models have the same columns in the same order
    select * from {{ ref('stg_ba') }}
    union all
    select * from {{ ref('stg_arbeitnow') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by lower(title_clean), lower(coalesce(company, '')), lower(coalesce(city, ''))
            order by case source when 'ba' then 1 else 2 end, posted_date desc
        ) as rank_in_group,
        count(*) over (
            partition by lower(title_clean), lower(coalesce(company, '')), lower(coalesce(city, ''))
        ) as found_on_sources
    from all_jobs
)

select
    source || ':' || job_id as job_key,
    source,
    job_id,
    title,
    title_clean,
    company,
    city,
    is_remote,
    salary_min_eur,
    salary_max_eur,
    posted_date,
    url,
    description,
    found_on_sources,
    first_seen_at,
    last_seen_at
from ranked
where rank_in_group = 1
