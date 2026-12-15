---
paths:
  - "sound-engine/**"
  - "audio-service/**"
  - "cmake/**"
  - "**/CMakeLists.txt"
  - "CMakePresets.json"
---

# C++: style, build and tools

Our C++ is a **pragmatic functional style**: plain data, free functions, immutable values by default, mutation on purpose. `.clang-format` and `.clang-tidy` enforce formatting and naming; this is what they can't.

- **Data is plain structs:** aggregates with public fields, default member values (the built-in settings) and designated initializers (`StringConfig{.gain = 0.25}`); no getters or setters. A `class` with private state only to protect an invariant or own a resource (RAII), and rarely.
- **Behaviour is free functions** in the library's namespace (`pianolab::models`), pure wherever possible: inputs by value or `const&`, the result returned, no hidden state. Results `[[nodiscard]]`; audio-thread functions `noexcept`. Maths (tuning, coefficients, modal frequencies, hammer curves) is always pure.
- **Immutable by default, mutable on purpose:** `const` locals and returning new values (`StringState next = strike(state, ...)`); mutate for performance or inherent state (audio buffers, per-block state, storage set up front), locally and visibly: a non-`const` reference or a `std::span<float>` parameter means "this writes here". Never mutate through hidden or shared state.
- **No home-made functional programming:** no monads, currying, point-free style, combinator libraries or chains of `std::function`. The standard library's own are fine (`std::optional` and `std::expected` with `and_then`, `transform`, `or_else`; ranges views) where they read clearly; plain `for` loops are often clearest.
- **Polymorphism is `std::variant` with `std::visit`, never inheritance;** the one exception is a third-party interface that requires it (JUCE's audio callback), in a thin adapter in `audio-service/`.
- **Real-time rules:** nothing called while rendering may allocate, lock, block, throw or do I/O. Setup functions (`prepare...`, `make...`) may allocate; rendering may not (the no-allocation test enforces it). Fixed-size data on the audio path; buffers are `std::span<float>`; model state `double` where precision matters.
- **Threads share immutable snapshots or queues, never mutable fields:** settings reach the audio thread as new snapshots, events through `rt::SpscQueue`, single numbers as atomics.
- **Errors are values, recovered and reported, never fatal:** no aborting `assert`s, nothing on the audio thread throws, and every audio-path problem has a defined fallback (clamp, skip, split, silence) recorded in `Diagnostics`. Fallible operations return `std::expected<T, Error>` (our `Result`); "maybe" is `std::optional<T>` (our `Option`). One error type, `Error{message}`, with a clear message; no error enums or hierarchies until a real need shows. Our code never throws and nothing catches by type; the audio service has one catch-all at its outer boundary. Tests are the strict part: normal use keeps diagnostics at zero, and each problem has a test of its recovery and its record.
- **Naming:** `PascalCase` types and concepts, `camelCase` functions and variables, `lower_case` namespaces (clang-tidy). **Template parameters are single letters** for up to three (`C` config, `V` value, `K` key model, `F` function, `R` result, else `T`, `U`; a pack is plural, `Ts`), descriptive words only beyond three; say what a letter stands for when it isn't obvious.
- **Layout:** one topic per header and source pair, `snake_case` file names; public headers in `include/pianolab/<library>/`, so includes read `<pianolab/engine_core/...>`. Every declaration gets a doc comment: [cpp-doc-comments.md](cpp-doc-comments.md).
- **Modelling code cites its sources** (paper, book or URL) in a comment beside the decision it informs.
- **C++23 features:** only those [cpp23.md](cpp23.md) lists, supported by every target compiler.
- **The engine boundary:** nothing in `sound-engine/` uses JUCE, networking, JSON or `audio-service/` ([architecture.md](architecture.md)); a new sound-engine target is listed in `pianolab_engine_rules()` in `sound-engine/CMakeLists.txt`.
- **Dependencies:** pinned in `cmake/Dependencies.cmake` with version and SHA-256, behind our own interfaces ([dependencies.md](dependencies.md)). JUCE is compiled once, in its own static library (`audio-service/juce`), its `#define`s in one place, its headers system includes.
- **Build and check through npm**, never raw `cmake` (the scripts set up the Visual Studio environment): `npm run check` before handing over, `npm run format` to apply clang-format; `npm run build:audio -- <preset>` and `test:audio -- <preset>` take `dev` (optimised with debug info, the everyday build), `release`, `asan` (the sound engine under AddressSanitizer, without JUCE), and for builds `benchmark` and `fuzz`.
- **Compilers and warnings:** MSVC is the primary compiler, `/W4 /permissive- /WX` on our code (not dependencies); clang-tidy (bugprone, performance, modernize, concurrency, curated readability and Core Guidelines checks) is a second compiler's eyes; clang-format is LLVM style, 4-space indents, 100 columns, from LLVM 23. Each OS builds natively, never cross-compiled.
- **Exploit mitigations** on everything MSVC compiles, ours and the dependencies built with it: Control Flow Guard (`/guard:cf`) and CET shadow-stack compatibility (`/CETCOMPAT`), with ASLR and DEP; a test reads the built `piano-lab-audio.exe`'s headers with `dumpbin` and fails unless both are on. Not in the ASan build, which can't have them.
- **Tests are Catch2 v3 through CTest,** real objects, headless, no mocking framework; they also pass under AddressSanitizer. Fuzz targets are libFuzzer through MSVC's `/fsanitize=fuzzer` with ASan, in their own `fuzz` preset ([security.md](security.md)).

## Why and sources
- **The style:** agents write most of the code, and plain data with pure functions is the easiest to read, test and change; variants instead of inheritance keep a closed set of models inline, with no allocation and no virtual dispatch. Single-letter template parameters never look like real types.
- **C++23** (from C++20 on 2026-11-22): every target compiler has `std::expected`, our `Result` (MSVC 19.33+, GCC 12+, Clang 16+, Apple Clang 15+), and JUCE 9 and Catch2 build cleanly with it. Costs: Linux needs GCC 13+ or Clang 17+ (Ubuntu 24.04, not 22.04), shipped Linux binaries need care with the C++ runtime, macOS needs Xcode 15+.
- **MSVC first:** the best JUCE support, the debugger, AddressSanitizer. clang-tidy from day one keeps the code portable; ThreadSanitizer joins once Linux builds exist (#57).
- **The `dev` preset is optimised:** a debug build rendered about 25 times slower (88 strings needed four cores; `npm start` crackled); memory errors are the `asan` build's job (step 2.1).
- **Mitigations on dependencies too:** Control Flow Guard only protects calls in code compiled for it (0.6).
- **Catch2:** readable assertions, float matchers (`WithinAbs`, `WithinRel`) for audio checks (0.1).
- **Citing sources in code** keeps every modelling idea traceable on GitHub, serves researchers and documents prior art ([distribution.md](distribution.md)).
- Settled in steps 0.1, 0.2, 0.6 and 2.1; moved from `engine/docs/coding-style.md` and the plan on 2026-12-15 (#38).
