# open-grand-piano

An open, cited, parametric model of a grand piano.

The grand piano is more than three centuries old, yet the details of how one is built are surprisingly hard to find. Makers keep their scale designs as trade secrets, published sources each cover one corner of the instrument, and most of the know-how lives with a small community of rebuilders and technicians. This project gathers what can be found into one open reference piano. Every part is drawn, every dimension says where it comes from, and anyone can use it, check it and improve it.

It starts as a 2D section (a slice through the piano along one string) and grows into a 3D model. The same dimensions feed physical simulations of the instrument (finite-element models of its strings and soundboard) and, one day, a virtual instrument built from them.

## Why: four links of one chain
A grand piano sounds exquisite, but it's too big and too expensive for most people ever to own. A mid-range digital piano is a fair compromise, but its sound is the maker's, and so are its limits. This project aims at the alternative: a virtual instrument good enough to stand in for a grand, and a way to live with it at home.

1. **The reference piano** (`model/`, `blender/`) pins down the geometry, every dimension cited or designed.
2. **The FEM study** (`fem-study/`) turns that geometry into a ground truth: the frequency structure a real string, hammer and supports produce.
3. **The real-time engine** (`engine/`) is refined against that ground truth, where a wide parameter space alone couldn't pin it down.
4. **The cabinet** (`cabinet/`) gives the instrument a home: a digital piano, a PC, speakers and audio gear that look like a piano in a living room rather than a cluttered studio, with visualizations now and build instructions later.

## Where it stands

- **The section:** the parts of a grand piano, from the key slip to the tail and from the floor to the lid, as profiles along middle C's slice, each becoming a CAD solid in its turn (middle C's strings and what they bear on so far). Most still come from a first prototype, laid out like the Steinway Model M section in Mario Igrec's *Pianos Inside Out*, and are estimates.
- **Drawn from parameters, each sourced or designed:** middle C's string path and its hammer, the soundboard, ribs and bridge, the plate and pinblock, the shell and lid at concert size with the lid's prop, and middle C's key and action, with its damper and three pedals working as one mechanism, pressed slowly. The research behind the values is in [docs/research/](docs/research/).
- **Next:** the owner's choice, among [the issues](https://github.com/kdaquila/open-grand-piano/issues). The plan the model was built from until 2026-12-15 is in git: [docs/plan/ at 345757d](https://github.com/kdaquila/open-grand-piano/tree/345757d15352002f42357f5eabd1bc3309902bfa/docs/plan).

## What's in the repository

| Folder | What it holds | License |
|---|---|---|
| `model/` | The piano's definition: its parts, their profiles in millimetres, the anchors they hang from, the mechanism and its poses, the joins, and where each value comes from. Plain Python with no Blender or CAD library, so anything can read it. | CC BY 4.0 |
| `cad/` | The parts as CAD solids in code (build123d), built from `model/`'s parameters and exported by `uv run piano export` to `artifacts/` (STEP and glTF, made locally and git-ignored); middle C's strings, agraffe, bridge, pins, felts and felts, moving hammer and backcheck so far ([the pipeline](.claude/rules/cad.md)). | MIT |
| `blender/` | Dresses and renders the CAD parts in Blender, and tests the dressing. | MIT |
| `strength/` | Strength studies on `model/`'s numbers: the plate's struts as a frame of beams under the strings' pull (`uv run piano struts`). | MIT |
| `src/grandpiano/` | The command line, `uv run piano ...`. | MIT |
| `fem-study/` | The FEM study: a slow, high-accuracy finite-element simulation of middle C's string, its supports and hammer, built hands-on with the owner. Its own uv project (Python 3.15, JAX); how to run it is the `/fem-guide` skill. | MIT |
| `engine/` | The real-time engine (piano-lab): a physically modelled piano in C++, with its audio service, web server and touch-first web UI. On hold until the model and the FEM study give it targets. Its own build and gate (`npm run check`, from `engine/`); see [its README](engine/README.md). | MIT |
| `cabinet/` | The cabinet: furniture that holds a MIDI keyboard, a PC, an amplifier, an audio interface and speakers, modelled in Blender by script. Its own uv project and gate (`uv run cabinet check`, from `cabinet/`); see [its README](cabinet/README.md). | MIT; its textures are CC0 |
| `docs/` | The [glossary](docs/glossary.md) and [research notes](docs/research/). | CC BY 4.0 |
| `.claude/` | The project's knowledge for Claude Code: topic rules (`rules/`, the decisions and their sources) and skills (`skills/`, how to use each part and the workflow). | CC BY 4.0 |
| `references/` | The owner's own reference photos (see its README). | CC BY 4.0 |

**Licensing:** the code is MIT ([LICENSE](LICENSE)). The model itself (its dimensions, drawings, renders and docs) is [CC BY 4.0](LICENSE-MODEL.txt): use it for anything, commercial work included, as long as you credit this project. Bare measurements are facts and belong to no one; the license covers the drawings and the way the model is put together.

## Working on it

The repository is made to be worked with through [Claude Code](https://claude.com/claude-code): open it and ask. What it knows lives where Claude loads it, once:
- **The work** is [the issues](https://github.com/kdaquila/open-grand-piano/issues), each a step with a spec; their status, priority and dates live on the issue. [kdaquila/issue-graph](https://github.com/kdaquila/issue-graph), a separate project, provides a customised view of them as a graph.
- **The decisions**, each with its reasoning and sources, are topic rules in each part's `.claude/rules/`.
- **How to use each part** is a guide skill in [`.claude/skills/`](.claude/skills/).
- **Sources and honesty:** every value says where it comes from (a citation, *design* or *estimate*), the piano is its own design, and drawings are original; the full rule is [.claude/rules/sources.md](.claude/rules/sources.md).

## The model

Every part of a grand, sliced along middle C (C4), the string the FEM study models, becoming CAD solids part by part (the agraffe first). Its data is `model/`; `uv run piano export` writes the CAD parts' STEP and glTF, `uv run piano render <part>` renders one in Blender (5.3 or newer), `uv run piano drawing --cut "middle C"` draws an exact 2D section cut from them, `uv run piano open` shows them all in place in Blender's window, with a button that hides the case, and `uv run piano report` prints what the model measures; how to use and read it is the `/model-guide` skill ([.claude/skills/model-guide/](.claude/skills/model-guide/SKILL.md)), and its decisions are the topic rules in [.claude/rules/](.claude/rules/), starting from [model.md](.claude/rules/model.md).

## Checking it

- The model: `uv run piano check`, the quality gate without Blender (formatting, lint, types, the rules and skills, the tests, the model's data and the CAD parts' solids), and `uv run piano render --selftest`, the CAD parts' dressing and the assembly scene tested in Blender headless; `uv run piano overlaps`, run when a change could make parts collide, measures every pair of CAD parts through every pose; what each checks is in `/model-guide`. `uv run piano format` formats the Python.
- The FEM study has its own checks, run from `fem-study/`: `uv run pytest` (the fast bin, about two minutes; `-m dormant` for the slow checks), `uv run pyrefly check`, and ruff, which `piano check` also runs over it.
- The real-time engine has its own gate, `npm run check`, run from `engine/` (it needs Visual Studio, LLVM and Node; see [the engine's building guide](.claude/skills/engine-guide/building.md)).
- The cabinet has its own gate, `uv run cabinet check`, and self-test, `uv run cabinet grand --selftest`, run from `cabinet/` (see [cabinet/README.md](cabinet/README.md)).
