# 05: Slice 1: interactive checks

**What to build:** two checks the maintainer runs by hand in the interactive terminal with a throwaway plugin, then reports back:
- **20-turn Bridge check:** a Bridge injected at turn 1 is checked for being followed at turn 20, in 3 sessions.
- **`systemMessage` in the terminal:** how a Nudge sent as `systemMessage` looks.

**Blocked by:** None

**Status:** needs-human

- [ ] 20-turn: if the Bridge's rule holds at the last turn in at least 2 of 3 sessions, the fading-Bridge fallback stays out of scope; otherwise it comes back into scope before ticket 15.
- [ ] `systemMessage`: passes if the Nudge shows as one visible line; otherwise another Nudge channel is chosen before ticket 08.
- [ ] Both results recorded in the hook payload file.

- **Route:** human — needs an interactive terminal session and a person to judge what is shown and followed
