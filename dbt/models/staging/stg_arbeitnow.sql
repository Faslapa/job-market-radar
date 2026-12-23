with source as (
    select * from {{ source('raw', 'jobs') }}
    where source = 'arbeitnow'
)

select
    source,
    job_id,
    trim(payload ->> 'title')                                        as title,
    trim(regexp_replace(payload ->> 'title',
        '\s*\(\s*([mwfdx]\s*/\s*){2}[mwfdx]\s*\)|\s*\(all genders\)', '', 'gi'))  as title_clean,
    trim(payload ->> 'company_name')                                 as company,
    nullif(trim(payload ->> 'location'), '')                         as city,
    (payload ->> 'remote')::boolean                                  as is_remote,
    null::numeric                                                    as salary_min_eur,
    null::numeric                                                    as salary_max_eur,
    to_timestamp((payload ->> 'created_at')::bigint)::date           as posted_date,
    payload ->> 'url'                                                as url,
    payload ->> 'description'                                        as description,
    first_seen_at,
    last_seen_at
from source
