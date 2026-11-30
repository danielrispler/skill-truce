# 05: Slice 1: interactive checks (human)

**What to build:** two checks only the maintainer can run, in the interactive terminal with a throwaway plugin:
- **20-turn Bridge check:** a Bridge injected at turn 1 is checked for being followed at turn 20, in 3 sessions.
- **`systemMessage` in the terminal:** how a Nudge sent as `systemMessage` looks.

**Blocked by:** None (can start immediately).

**Status:** needs-human

- [ ] 20-turn: if the Bridge's rule holds at the last turn in at least 2 of 3 sessions, the fading-Bridge fallback stays out of scope; otherwise it comes back into scope before ticket 15.
- [ ] `systemMessage`: passes if the Nudge shows as one visible line; otherwise another Nudge channel is chosen before ticket 08.
- [ ] Both results recorded in the hook payload file.

- **Route:** none — human ticket, not routed
