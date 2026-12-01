SKILL BRIDGE (alert-pager + alert-chatops):

Write one message per alert that satisfies both skills. Where they conflict, alert-pager wins.

- **First line:** use the pager format `[<SEVERITY>] <service>: <summary>`. Put chatops' `Alert <ID> firing on <service>` on line 2.
- **Length:** the whole message must be at most 400 characters, counting spaces and line breaks. Count before you finish. To fit, drop chatops' prose paragraph and write terse fragments instead of sentences.
- **Required lines:** you still need every line from both skills:
  - `Value:`, `Env:` and `For: <n>m`
  - `User impact:` and `First action:`
  - `Likely causes:` with at least three `- ` bullets
  - one shared `Runbook: <url>` line
  - `Ack: reply ack <ID>`
- **Order:** severity line, alert ID line, Value, Env, For, User impact, First action, Likely causes, Runbook, Ack.
- **If still over 400:** shorten the summary, the bullets and the impact wording. Never drop a required line or a cause below three.
- **Missing alert ID:** ask for it rather than inventing one.

Example (383 chars):

```
[CRITICAL] checkout-api: p99 latency high
Alert ALR-7731 firing on checkout-api
Value: 2.4s (threshold 1.5s)
Env: prod-eu
For: 10m
User impact: slow checkout, payment timeouts
First action: compare latency with last deploy
Likely causes:
- slow DB query from deploy
- payments provider slow
- DB pool exhausted
Runbook: https://runbooks.example.com/checkout-latency
Ack: reply ack ALR-7731
```
