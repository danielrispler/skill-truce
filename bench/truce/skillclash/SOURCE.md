# SKILLCLASH data pinned for the truce benchmark

- Source: https://github.com/prazmara/skillclash (paper "One Skill Takes Over: Clashing Agent Skills and a One-File Fix", arXiv:2610.25064)
- Commit: `2c48d277dbf7a959dd802217ac80ab50da42df8f`
- Licenses: code MIT (`LICENSE`), data CC BY 4.0 (`LICENSE-DATA`), both copied here unchanged.
- Attribution: Parsa Razmara, Seyedarmin Azizi, Ardalan Aryashad. Skills, merged files and prompts are theirs, unmodified.

What is copied, and from where:

| Here | From |
|---|---|
| `code/spec.py`, `code/jobs_core.py`, `code/jobs_extra.py` | `clashbench/` (the 16 jobs and their pure rule checkers) |
| `jobs/<job>/skills/<name>/SKILL.md` | `skills/<job>/A.md` and `B.md` |
| `jobs/<job>/merged/<name>/SKILL.md` | `meta/truce_agent/<job>_<P>.md`, P the Lead in `leads.json` (the arm labelled "SKILLCLASH merged"; truce never merges) |
| `jobs/<job>/job.json` `prompt` | the job's first held-out request (`tasks[0]`) |

`pin.py` redoes the copy from a clone. `leads.json` fixes the Lead per job (A for even positions in job-id order, B for odd) and was committed before any Bridge was generated; `bridges/<job>/` holds each blind Bridge (`bridge.md`), the record of how it was generated (`meta.json`) and the seeded truce data folder (`data/`). `build_suite.py` builds `skillclash.json`, the runner suite.
