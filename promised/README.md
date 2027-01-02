# What we promise about your specs

**A spec that is right in one version 1.x is right in every later 1.x.** It can still be read, it says the same, and what was proved of it is still proved. A new check that finds something in an old
spec warns, and does not make `fll check` or `fll ci` fail. A change of the language that breaks this waits for 2.0, and the [changelog](../CHANGELOG.md) then says what to do.

The promise starts at 1.0. It is tried from 0.12 on: a file for each version holds specs and stories of that time, its whole syntax with an example at every
rule, and what the checker of that time said of them. [`checker/test_promise.py`](../checker/test_promise.py) holds the tools of today to all of it before anything is merged. These files are never changed.

Not promised: the words of a message or a report, the layout of a page, and the files that a tool makes for itself. The end numbers of a command (0, 1 and 2) are promised. What `fll dotnet`, `fll java` and
`fll pack` made is made again with the same command after an update.
