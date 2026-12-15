---
paths:
  - "fem-study/fem_study/io/**"
  - "fem-study/fem_study/runs/**"
---

# FEM study: what a run records and how results are read

How to run and view today's runs: the `/fem-guide` skill.

## What a run records
- **At audio rate (48 kHz):** the forces on each support; kinetic, strain and total energy; tension (the speaking length's average and about 6 cuts, including the back lengths); a few probe points; the amplitude of each linear mode. About a gigabyte per second of sound at most. Low-pass filter each signal before thinning it to audio rate.
- **Full-wire snapshots:** a few hundred, for animation and debugging, plus a rolling buffer of recent states saved when a watchdog fires (energy appearing from nothing, NaN, a contact force dropping to zero, a node moving implausibly far).
- **Where:** `fem-study/results/<run>/` (git-ignored), with a manifest (settings, git commit, date), the mesh and snapshots for ParaView (VTU, XDMF), the bridge force as WAV, and the traces as NumPy files. **Make pictures from these files, never by re-running.**
- The felt gate's drop record is its own format (JSON Lines, checkpoints beside it): [fem-felt-gate.md](fem-felt-gate.md).

## How results are read
- **Mechanical outputs are automatic; judgement is on demand.** Anything that needs pattern recognition (which peak is which partial, glide or inharmonicity curves built from peaks) is done by the owner or an agent looking at the raw spectra, not plotted automatically.
- **Modes are identified by their shape** (projection onto the computed modes), not by frequency.
- **Every headline number is measured two independent ways,** for example inharmonicity from the eigenvalue solve and from spectral peaks, or glide predicted from the recorded tension and measured from the modes' phases. Agreement confirms it; disagreement is a finding.
- **Test the analysis on dummy data with known answers** before trusting it on real runs, including hard cases (close peaks, beating, a phantom on a partial, a partial at a node).
- **The views:** ParaView on the owner's PC for 3D (snapshots, debugging); a published three.js page for quick looks on a phone; the spectra overlay (spectra from several times, zoomable, against reference stick ladders: harmonic, stiff-string, longitudinal, and sums of partials for phantoms; A − B between runs; a window-length slider), the owner's preferred view, read the way diffraction patterns are read against a reference card; compact derived views (energy per mode over time, best as a residual against the chosen fade so only transferred energy shows; the polarisation ellipse's tilt and ellipticity every period; tension summaries; total energy); and the engine's sound analysis, `engine/analysis/` (`npm run analyze`, from `engine/`), for spectrograms and per-note measurements, so FEM runs and the engine's renders are measured alike.

## Why and sources
- A robust automatic peak tracker would be a project of its own, so judgement stays with a reader of the raw spectra.
- Pictures from files: runs take days ([fem-string-solid.md](fem-string-solid.md)), so a figure must never need one again.
- A tour of these views with dummy data (a cartoon string, not predictions) was published for the owner as an artifact on 2026-12-09.
- Decided 2026-12-09 in the FEM plan; moved here by #37 (2026-12-15). Sharing one measuring tool between the FEM study and the engine is an open issue.
