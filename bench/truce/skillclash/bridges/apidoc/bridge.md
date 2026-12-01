SKILL BRIDGE (apidoc-reference-card + apidoc-integrator-guide):

Write one entry per endpoint that carries every field from both skills.

- **First line:** use the method and path alone in plain text, with no `###` heading and no backticks. This overrides the reference-card heading rule.
- **Field lines:** include all of these, each on its own line:
  - `Stability: stable|beta|deprecated`
  - `Content-Type: <media type>`
  - `Auth: <scope>`
  - `Since: v<version>`
  - `Idempotent: yes|no`
- **Parameters:** always include the table with the header `| Name | In | Type | Description |`.
- **Example call:** include exactly one `$ curl ` line.
- **Responses:** always include a `Responses:` line followed by at least three `- <code>: <meaning>` bullets.
- **Length:** aim for 90 words or fewer by keeping the summary to one sentence and the descriptions and bullet meanings to a few words. If the full table and response list cannot fit in 90 words, keep them anyway and go over the limit. Never drop a parameter or a status to save words.
- **Missing facts:** if the request lacks the version, scope, or stability, ask for it rather than inventing a value.

Example:

```
GET /v1/orders/{id}

Returns one order by ID.

Stability: stable
Content-Type: application/json
Auth: orders:read
Since: v2.1
Idempotent: yes

| Name | In | Type | Description |
|------|----|------|-------------|
| id | path | string | Order ID |

$ curl -H "Authorization: Bearer $TOKEN" https://api.example.com/v1/orders/ord_1

Responses:
- 200: order returned
- 403: scope missing
- 404: order not found
```
