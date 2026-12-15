---
paths:
  - "sound-engine/**/*.{hpp,cpp,h}"
  - "audio-service/**/*.{hpp,cpp,h}"
---

# C++ doc comments

- **Every function, type, concept, type alias and namespace-level constant you add or touch has a `///` doc comment:** public and internal alike, including anonymous-namespace helpers and test helpers.
- **Skip only:** lambdas, `TEST_CASE`s (the test name is the description), and a `.cpp` definition of a function documented at its declaration (document once, where it's declared). A set of standard overloads (the `operator new`/`delete` family) may share one comment.
- **First sentence: what it does or returns.** Then what the signature doesn't say: units (seconds, samples, Hz, 0 to 1), what bad input does (recovered and recorded, or the `Error` returned), real-time safety, which parameters it writes to, and the sources for modelling choices. Say what each template parameter stands for when the letter isn't obvious.
- **Style:** `///` above a declaration, `///<` after a struct field. Plain prose with names in backticks; no boilerplate `@param` tags that only repeat a name. Fields get a comment when their meaning or units aren't obvious from the name.
- **Before handing work over, scan your diff for undocumented declarations.** No tool checks this yet.

## Why and sources
Agents read the code more than anyone, and a first sentence plus units and failure behaviour is what they need to call a function safely. Rule 9 of the C++ style, settled in step 0.2; moved from `engine/docs/coding-style.md` on 2026-12-15 (#38).
