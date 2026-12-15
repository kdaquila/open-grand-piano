---
paths:
  - "sound-engine/models/src/hammer.cpp"
  - "sound-engine/models/include/pianolab/models/hammer.hpp"
  - "sound-engine/models/tests/hammer_tests.cpp"
  - "web-ui/src/touch.ts"
  - "web-ui/src/Touch.tsx"
---

# The hammer and the touch

- **The hammer is simulated live, sample by sample, against the moving string while they touch,** never precomputed per velocity, so a re-strike meets the string as it is.
- **The felt is Stulov's hysteretic felt in its short-memory form:** F = K(xᵖ + τ d(xᵖ)/dt), never pulling. Curves: `hammer.mass`, `hammer.feltStiffness` (K), `hammer.feltExponent` (p), `hammer.feltLoss` (τ, seconds), `hammer.strikePosition` (a share of the string's length; partials with a node there vanish).
- **The contact is solved in substeps, a leapfrog** (half a push, each mode's exact turn, half a push), energy given within 1% of energy lost at any rate from 8 to 384 kHz; at least 2 substeps a sample, the contact turning at most 0.2 radians in one (up to 256 a sample). The felt's loss is semi-implicit, c v/(1 + c give dt), stable at any step. Each substep pushes, turns and finds the strings' position in one pass.
- **The hammer leaves when its felt is no longer squashed and it's moving away,** or after 50 ms; until then it can bounce and strike again in the same blow.
- **The knock comes from the strike itself:** while the hammer is on the string the bridge feels the string's push as it is, a short hard shove that sets the board ringing; nothing is added for it.
- **The built-in hammers are Chabassier and Duruflé's Steinway D hammers, fitted:** each curve is its published one times a smooth ratio along the keyboard (a level, tilt and bend in logarithms over A1 to A6, flat beyond), within physical bounds ([references.md](references.md)). The felt's loss keeps its published curve. Take a strike position from makers' measurements (1/8 to 1/9 in the bass and middle) when the references can't tell it from the mass.
- **`hammer.unevenness`:** how unevenly a key's strings are struck, a curve in percent; built in at 0 (0.01%, a curve's least). 20% is the physical estimate.
- **The touch belongs to the keyboard, not the piano:** `[touch]` (`touch.slowestHammer`, `touch.fastestHammer`, 0.01 to 12 m/s; `touch.weight`, −1 to 1, the curve's exponent 4^weight) is never in a preset, so changing piano never changes the touch. One touch for every input (MIDI, on-screen, rendered files). Velocity 1 is the slowest hammer, 127 the fastest (engine velocity is MIDI's / 127); each step adds the same dB with the built-in touch. Changes apply from the next strike.
- **`string.gain` is a true peak, strike included:** the fastest hammer makes nothing clip. (Since 6.5 it is the whole piano's level at the ears: [hearing.md](hearing.md).)
- **A low `detail` is louder, not only duller:** the hammer feels every partial; with fewer, it stays longer and pushes the fundamental harder. The built-in detail renders every partial: a heavy hammer's strike settles only with partials up to about 14 kHz at A4.
- **Invariants (tests):** each key struck with eight times the substeps gives the same strike within 3% (A0 hard), 4% at C8; struck on a string, the felt's force runs above its spring force while squashed further and below it as it recovers (over 5% each way), not at all without the loss; contact shortens as the hammer speeds up; the knock lies 14 to 23 dB under the note from C4 up, and a less damped board rings it longer.

## Why and sources
- **Live** (4.4, 2026-12-01, the owner's call): after Bank, Zambon and Fontana's real-time modal piano, IEEE TASLP 2010. The power law (p about 2 to 3.5 on real hammers) is Hall and Askenfelt's and Russell's measurements.
- **Hysteresis** (7.2, 2026-12-07): Stulov, JASA 97(4), 1995; Stulov and Kartofelev, 2009. The full law fades its memory over microseconds, far shorter than a contact of milliseconds, so it reduces to the short form, as Chabassier and Duruflé use it (*Physical parameters for piano modeling*, INRIA RT-0425, 2012). Their hammers: mass 11.1 g at A0 to 5.7 g at C8, stiffness 5.0 × 10⁷ to 2.1 × 10¹², exponent 2.28 to 3.54, loss 4.6 ms to 0.73 µs; their printed loss formula has a sign slip, so their tables' R/K = 10^(−0.04366 i − 2.294) is used. More loss **steepens** the strike (brighter), contrary to what was expected; heavier, softer hammers are what darken. 4.4's first hammers were Chaigne and Askenfelt's C2, C4, C7 (JASA 95(2), 1994).
- **The fit** (7.5, refitted after 6.6 in 8.1; Claude's calls): about 9.7 g at middle C, the bass a little lighter and struck a little nearer the end, the felt 3 to 4% softer from A2 to A5. Strike position and mass can't be told apart by the references, nor felt stiffness and exponent except as a mix (7.6); a staged fit is planned (#42). The felt's loss, within a factor of 2, moves no measurement by an eighth of a margin. Substeps rose from 1 to 2 because the fitted bass felt is firm from first touch (A0 hard was 3.5% slow, C8 11% off); the worst block costs 28% more.
- **The touch** (4.5, the owner's calls): keyboards differ in which velocities they send (as Pianoteq's users ask for); a render of a MIDI file sounds as it plays live. Peak level rises in proportion to hammer speed (Goebl, Bresin and Galembo, JASA 118(2), 2005), hence even dB steps. 0.25 m/s from Goebl et al.'s ppp; 6 m/s within Boutillon's 0.11 to 6.83 m/s (JASA 83(2), 1988); Boutillon's 0.1 m/s left the treble pp barely audible. A touch per keyboard can be added later without breaking files; a "play soft to loud" calibration belongs to #44.
- **True peak** (4.4, 2026-12-03, the owner's call): with a live hammer the top keys' strike is louder than their ringing; adding back the missing modes' share as one static term made a thump at every strike, refused by the click tests. 6.5's board brought the knock and made the top keys ring as loud as their strike.
- **Unevenness at 0** (9.1, 9.2, the owner's choice): an uneven strike puts more into strings moving against each other, which ring on; at 20% the comparison was no better. Measure it again when the losses are fixed (#42).
- **The treble hammer** gives its strings only about 4% at C6 and 1.5% at C7 (the strike point, not the loss): a clue that a real one gives more (7.2).
- Moved from the plan on 2026-12-15 (#38).
