"""What a part of the section is."""

from dataclasses import dataclass

from model.shapes import Band, Shape


@dataclass(frozen=True)
class Part:
    """One part of the section.

    id: the part's number in the section's numbering (from Igrec's Model M section; a letter marks a
        part split out of it), unique; name: its name in docs/glossary.md; aka: its other names.
    system: the system it belongs to (SYSTEMS in section.py); anchor: the anchor it hangs from
        (ANCHORS in section.py), which moves it until it is drawn from parameters of its own.
    src: where its dimensions come from: "estimate", or a citation (title, publisher, page or URL).
    note: caveats on the source, such as "Model M only" or "a typical range".
    parent: the part it's fixed to and moves with, if any (the hammer's felt and head on its shank),
        drawn before it.
    across: its band across the keyboard, (z0, z1) in mm from middle C's plane towards the treble,
        for shapes without their own; None takes its system's (section.py).
    """

    id: str
    name: str
    aka: str
    system: str
    anchor: str
    desc: str
    shapes: tuple[Shape, ...]
    src: str = "estimate"
    note: str = ""
    parent: str = ""
    across: Band | None = None
