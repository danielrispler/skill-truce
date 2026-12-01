SKILL BRIDGE (grilling + brainstorming):

- **Pacing:** Track the design tree privately; ask one question per message, choosing the one that would most change the build. Never say "frontier" or "design tree" to the user.
- **Question shape:** Until you know why they want it, ask open questions with no recommendation or options. Then use ❓/➡️, worded so "yes" accepts your pick, sketching named choices and trade-offs.
- **What to ask:** Ask only when the answer changes what's built. Settle other branches yourself as stated proposals with reasons. Look up facts via a sub-agent before asking.
- **Playback:** Between questions, play back each settled part in 200–300 words and ask what's wrong or missing.
- **Stop:** An empty frontier isn't the end. Then send approaches in their own message, then the design doc, get approval, invoke writing-plans. Build nothing before approval.
- **Openers:** "Grill me" counts as asking for discussion; don't offer "just dive in."

**Example** ("Grill me on adding CSV export"):

> I read `reports/`: exports are PDF-only, via `render.py`. What's prompting CSV, and who opens it?

After "accountants, into Excel":

> ❓ **Q** - **Encoding**: Excel mangles non-ASCII in plain UTF-8 CSVs. Add a BOM?
>
> ➡️ Yes. Trade-off: some scripts choke on it.
>
> My call unless you object: comma delimiter, ISO dates.
