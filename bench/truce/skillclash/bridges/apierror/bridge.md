SKILL BRIDGE (api-errors-internal + api-errors-public):

When you write an API error response body, produce one merged object that meets both skills, with these resolutions:

- **Output shape:** Your reply is exactly one JSON object and nothing else, with no text before or after it. Put the developer hint inside the JSON in a `hint` field. Its value still starts with `Hint:` and says how to fix the request.
- **Key naming:** Use snake_case for every key, including `error_code`. Never use camelCase, even for fields that come from the public skill.
- **Code value:** Write `error_code` as lowercase snake_case (e.g. `rate_limit_exceeded`), and use that same slug in the `docs` URL.
- **Required fields (all of them):**
  - `error_code`
  - `message`: a human-readable explanation
  - `status`: an integer
  - `retryable`: a boolean
  - `docs`: an `https://` URL
  - `timestamp`: UTC, in the form `2026-03-02T10:15:00Z`
  - `severity`: `low`, `medium` or `high`
  - `details`: a non-empty list of specifics
  - `hint`

Example (a 404 for an unknown order ID on GET /v1/orders/{id}):

```
{
  "error_code": "order_not_found",
  "message": "No order exists with ID ord_123.",
  "status": 404,
  "retryable": false,
  "docs": "https://docs.example.com/errors/order_not_found",
  "timestamp": "2026-03-02T10:15:00Z",
  "severity": "low",
  "details": ["order_id=ord_123", "endpoint=GET /v1/orders/{id}"],
  "hint": "Hint: check the order ID, or list your orders with GET /v1/orders."
}
```
