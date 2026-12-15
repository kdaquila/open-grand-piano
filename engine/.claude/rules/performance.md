---
paths:
  - "sound-engine/benchmark/**"
  - "sound-engine/models/src/mode_kernel.hpp"
  - "sound-engine/models/src/mode_kernel_body.inl"
  - "sound-engine/models/src/mode_kernel_plain.cpp"
  - "sound-engine/models/src/mode_kernel_avx2.cpp"
  - "sound-engine/models/tests/vector_unit_tests.cpp"
  - "sound-engine/test-support/pianolab/testing/cpu.hpp"
  - "sound-engine/engine-core/include/pianolab/engine_core/render_config.hpp"
  - "audio-service/live/src/monitor.cpp"
  - "audio-service/live/include/pianolab/live/monitor.hpp"
  - "scripts/audio/benchmark.ts"
  - "scripts/audio/benchmarking.ts"
---

# Performance

- **Everything that rings stays under half the time budget:** all strings and the board, pedal down, under 50% of one core. The worst case (all 88 keys struck at once) must fit its block. A step that adds cost finds savings; little room is left.
- **Cost goes where it's heard:** the stretch every 64 samples, longitudinal modes only while audible, the hammer only during contact, a unison struck as shared motion, sympathy by fixed gains, the body only as gains recomputed when it changes.
- **AVX2 is chosen at start by the host program:** standard C++ can't ask the CPU, so the program says, through `RenderConfig::vectorUnit` (not a setting): the audio service asks JUCE (`juce::SystemStats::hasAVX2`); tests and the benchmark ask `test-support/pianolab/testing/cpu.hpp`.
- **The plain and AVX2 builds are bit-identical:** the same sums in the same order, from one source (`mode_kernel_body.inl`); no fused multiply-add (no `/fp:contract`). A test renders a passage both ways and compares every sample.
- **Keys render a whole block; the board takes it in 64-sample pieces:** each key renders the block into its own row of force, the board takes all rows a piece at a time, its loops through the strings' vector kernel.
- **The benchmark times a ratio, not a time:** `sound-engine/benchmark` renders a second of A4 held, all 88 held, and all 88 struck at once at the softest strike, through the real `render` in 480-sample blocks at 48 kHz, against a bare loop of the same arithmetic (one mode turned at a time, so vector width doesn't move it) in the same run; 31 turns each, the fastest counts. Its own `benchmark` preset (optimised, no JUCE, no tests).
- **The gate fails 25% over `baseline.json`,** which names its vector unit (a computer without AVX2 isn't compared with it). A change that costs more on purpose stores a new baseline with `npm run benchmark -- --update` in the same PR, so the review sees the cost. The baseline comes from the owner's laptop; another CPU may need `--update`.
- **The load is the share of each audio block's time spent rendering it,** measured in the callback around everything it does; the audio thread keeps the busiest block's share and sums in atomics, and once a second the main thread sends a `load` event (`peak`, `average`), kept for `status` (`audio.load`, `piano-lab status`). It's the running build's.

## Why and sources
- **Half the budget** (milestone 2, kept at 6, the owner's choice). **The ratio** (1.3): raw times changed by more than half between runs on one laptop, the ratio stays within ~1%; six benchmarks at once stayed within 2%, and doing each mode's work twice fails the gate. Considered: Google Benchmark (a dependency, still raw times), a per-machine time baseline (fails on battery).
- **AVX2** (6.1, the owner's choice): one second of 88 held keys went from 49.7% to 39.2% plain and 33.3% AVX2. A third of the rest is turning modes, nearly as much gathering each partial's motion for the stretch (a transpose compilers don't vectorise; four layouts tried). An intrinsics transpose is the one possible exception if the board needs the time (the owner's call); per-strike substeps from each hammer's own speed would save more for soft strikes. Neither is done (#59). Rejected for the vector build: AVX2 intrinsics (break the standard-C++ rule, the maths written twice), a SIMD library such as xsimd or Google Highway (the first real dependency, for one loop), C++26 `std::simd` (MSVC hasn't it). The owner's principle: what's checked is the speed, not how it's reached.
- **Whole blocks** (6.5, Claude's call): handing a key 64 samples at a time copied its 21 KB state seven times as often, taking everything ringing to 72%.
- **Recorded costs** (where the baseline moved legitimately): with the board (6.5) 47 to 49% against 34% without; with sympathy (6.6) 47.5%; strings struck at once (7.2) 82 to 87% at full velocity, 93 to 97% softest, so the benchmark times the softest; 7.5's two substeps made the worst block 28% dearer (124% of real time for that one block, which no two hands can play). The 0.6 acceptance test of a flood of control messages counts 50 late blocks, one per 88-key round, on main too.
- Moved from the plan on 2026-12-15 (#38).
