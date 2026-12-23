with source as (
    select * from {{ source('raw', 'jobs') }}
    where source = 'ba'
),

renamed as (
    select
        source,
        job_id,
        trim(payload ->> 'stellenangebotsTitel')                     as title,
        regexp_replace(trim(payload ->> 'firma'), '\s+', ' ', 'g')   as company,
        payload -> 'stellenlokationen' -> 0 -> 'adresse' ->> 'ort'   as city,
        payload ->> 'verguetungsangabe'                              as salary_period,
        (payload ->> 'gehaltsspanneVon')::numeric                    as salary_from,
        (payload ->> 'gehaltsspanneBis')::numeric                    as salary_to,
        (payload ->> 'datumErsteVeroeffentlichung')::date            as posted_date,
        payload ->> 'description'                                    as description,
        first_seen_at,
        last_seen_at
    from source
),

salaries as (
    select
        *,
        -- yearly salaries only; values like 70 mean 70,000
        case when salary_period = 'JAHRESGEHALT' then
            case when salary_from < 1000 then salary_from * 1000 else salary_from end
        end as salary_min_yearly,
        case when salary_period = 'JAHRESGEHALT' then
            case when salary_to < 1000 then salary_to * 1000 else salary_to end
        end as salary_max_yearly
    from renamed
)

select
    source,
    job_id,
    title,
    trim(regexp_replace(title,
        '\s*\(\s*([mwfdx]\s*/\s*){2}[mwfdx]\s*\)|\s*\(all genders\)', '', 'gi'))  as title_clean,
    company,
    city,
    null::boolean                                                    as is_remote,
    -- anything outside 20k-300k a year is treated as a typo
    case when salary_min_yearly between 20000 and 300000 then salary_min_yearly end  as salary_min_eur,
    case when salary_max_yearly between 20000 and 300000 then salary_max_yearly end  as salary_max_eur,
    posted_date,
    'https://www.arbeitsagentur.de/jobsuche/jobdetail/' || job_id    as url,
    description,
    first_seen_at,
    last_seen_at
from salaries
