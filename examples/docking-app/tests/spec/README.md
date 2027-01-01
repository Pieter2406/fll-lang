# The rules of this app, held to it

These files stop a release that breaks a rule of the spec. [FLL](https://github.com/Pieter2406/fll-lang) made them: `pack.py` writes all but the adapter.

| File | What it is |
|---|---|
| the adapter | the only part that knows this app: it lays a situation down, calls the app's own code and tells what came out |
| `kept.json.gz` | the tests, made from the spec |
| `rules.json` | every rule, and whether a test would notice it broken |
| `known.json` | what may be otherwise than the spec or without proof, each with why. A person writes these reasons |
| `bugs/` | the case of each bug that was mended, one file each, made by `fll bug app.fll bug.json -o bugs/one.json`. The check plays them too |
| `gate.py`, `play.py` | the check. They need Python and nothing else |

Before every release: `python3 gate.py -- <the command that starts the adapter>`. It ends with 1 when the release must stop.
When the spec changed, or the adapter learned a command: run `pack.py` again (`fll pack app.fll <this folder> -- <the same command>`).
