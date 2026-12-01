SKILL BRIDGE (sql-house-style + sql-warehouse-conventions):

When both skills apply, write one query that satisfies both, using these resolutions:

- **Keyword case:** write every SQL keyword in lowercase, including `round`, `is null`, `as`, `and` and `limit`. Lowercase wins over UPPERCASE.
- **Header:** line 1 is `-- Owner: <team>`. Line 2 is `-- Purpose: <one sentence>`. Never drop either line.
- **Dates:** always use half-open ranges (`>=` start, `<` next period's start). Never use `between` or `<=`, even where the house-style example does.
- **Structure:** stage source rows in `with base as (...)` from `analytics.<table>`. Put the soft-delete filter `deleted_at is null` inside `base`.
- **Aggregates:** compute them in the outer select from `base`. Give each one an alias ending in `_cnt`, `_sum` or `_avg`. Wrap monetary or averaged aggregates in `round(..., 2)`.
- **Limit:** always end with `limit n`. If no size is requested, pick a sensible cap.

Example. Request: average order value per channel for Q3 2026, top 10 channels, table `orders`, owner `marketing-data`.

```
-- Owner: marketing-data
-- Purpose: average order value and order count per channel for Q3 2026
with base as (
    select
        o.channel,
        o.amount
    from analytics.orders as o
    where o.deleted_at is null
      and o.created_at >= '2026-07-01'
      and o.created_at < '2026-10-01'
)
select
    channel,
    count(*) as order_cnt,
    round(avg(amount), 2) as order_value_avg
from base
group by channel
order by order_value_avg desc
limit 10
```
