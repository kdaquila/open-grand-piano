"""Where two parts are meant to occupy the same space: a pin driven into a rail, a screw in its part, a
hinge's two halves on one centre pin. The solids have no holes drilled, so these pairs overlap in 3D;
every other overlap fails the check (overlaps.py), and so does a join that no longer overlaps.

Each join names its two parts by number, its kind, and how they meet. The kind says how far the two may
overlap (step 4.1a), which the check measures as the overlap's depth (overlap_mesh.depth: the thinnest
side of the smallest box round what their meshes share, square to the axes or at any angle), whatever
planes the two are drawn in, rods included (#120).

- **inserted:** a pin, screw, bolt, wire, rod or dowel (a, always the first) driven, screwed or passed
  into or through its host (b). The host may not lie wholly inside it.
- **inlaid:** a part (a) let into, set into or glued into a recess in its host (b): a lead, a bushing, a
  hinge's leaf, the shank's tenon. It may lie wholly inside its host, but not the host inside it.
- **hinged:** two parts turning on one centre pin, which isn't drawn: the fork round the pin overlaps.
- **contact:** screwed, bolted or glued face to face, seated, clamped or resting against: they may
  overlap by no more than CONTACT_DEPTH (the drawing's rounding and a little crush of felt).
- **notched:** one part in a notch, slot, window or pocket of the other that the drawing doesn't cut
  yet; any overlap is allowed until step 4.1b cuts it (the check lists them).
- **drawn:** an overlap the drawing makes on purpose, its reason in `how` (a string drawn straight where
  it coils round its pin).
"""

from dataclasses import dataclass
from typing import Literal

Kind = Literal["inserted", "inlaid", "hinged", "contact", "notched", "drawn"]
CONTACT_DEPTH = 0.5  # mm: how far two parts in contact may overlap (the agent's design, step 4.1a)


@dataclass(frozen=True)
class Join:
    a: str
    b: str
    kind: Kind
    how: str


JOINS: list[Join] = [
    # The case.
    Join("69B", "68", "inlaid", "let into a recess in the end block"),
    Join("69A", "69B", "inserted", "the fallboard's pivot pin in its flange"),
    Join("69A", "69", "inserted", "the pivot pin set into the fallboard's end"),
    Join("69A", "68", "inserted", "the pivot pin in the flange's recess in the end block"),
    # The keys.
    Join("8", "6", "inserted", "the balance pin driven into the balance rail"),
    Join("8", "2", "inserted", "the balance pin driven through the balance rail into the key frame"),
    Join("8", "9", "inserted", "the balance pin through the balance rail bearing"),
    Join("8", "15", "inserted", "the balance pin in the key's balance hole"),
    Join("8", "19", "inserted", "the balance pin through the key button"),
    Join("15", "9", "contact", "the key resting on the balance rail bearing, its fulcrum"),
    Join("4", "3", "inserted", "the front key pin driven into the front rail"),
    Join("4", "5", "inserted", "the front key pin through the front rail punching"),
    Join("4", "5A", "inserted", "the front key pin through the paper punchings"),
    Join("4", "15", "inserted", "the front key pin in the key's front mortise"),
    Join("15A", "15", "inlaid", "the key lead set into the key"),
    Join("18", "15", "inlaid", "the front key bushing glued into the key's front mortise"),
    Join("20", "15", "inlaid", "the balance key bushing glued into the key's balance hole"),
    Join("21", "15", "inserted", "the capstan screwed into the key"),
    Join("23", "15", "inserted", "the backcheck wire screwed into the key"),
    # The action.
    Join("41", "25", "notched", "the let-off rail screwed to the action bracket"),
    Join("26", "25", "notched", "the wippen rail screwed to the action bracket"),
    Join("43", "25", "notched", "the hammer rail screwed to the action bracket"),
    Join("40", "25", "notched", "the shank rest rail screwed to the action bracket"),
    Join("42", "41", "inserted", "the let-off screw through the let-off rail"),
    Join("42", "42A", "inserted", "the let-off button on its screw"),
    Join("27", "26", "contact", "the wippen flange screwed to the wippen rail"),
    Join("28", "27", "hinged", "the wippen hinged on its centre pin in the flange"),
    Join("30", "28", "hinged", "the jack hinged on its centre pin in the wippen"),
    Join("31", "30", "inlaid", "the jack tender glued into the jack's toe"),
    Join("30", "35", "notched", "the jack through the window in the repetition lever"),
    Join("30", "39", "notched", "the jack through the window in the repetition lever's cloth"),
    Join("32", "28", "inserted", "the jack regulating screw screwed into the wippen"),
    Join("32", "32A", "inserted", "the jack regulating button on its screw"),
    Join("33", "28", "inserted", "the spoon screwed into the wippen"),
    Join("35", "34", "hinged", "the repetition lever hinged on its centre pin in the post"),
    Join("36", "35", "inserted", "the regulating screw through the repetition lever"),
    Join("23", "22", "inserted", "the backcheck on its wire"),
    Join("45", "44", "inserted", "the drop screw through the hammer flange"),
    Join("46", "44", "hinged", "the shank's yoke on the flange's centre pin"),
    Join("47", "46", "inlaid", "the knuckle glued under the shank"),
    Join("46", "48", "inlaid", "the shank's tenon in the head's mortise"),
    # The dampers.
    Join("53A", "53", "inlaid", "the lead set into the underlever"),
    Join("52", "53", "hinged", "the underlever hinged on its centre pin in the flange"),
    Join("55", "54", "inserted", "the damper wire screw in the top flange"),
    Join("58", "54", "inserted", "the damper wire through the top flange"),
    Join("54", "53", "hinged", "the top flange hinged on its pin to the underlever"),
    Join("56", "54", "hinged", "the sostenuto tab pinned in the top flange's slot"),
    Join("58", "59", "inserted", "the damper wire through its bushing in the guide rail"),
    Join("58", "60", "inserted", "the damper wire screwed into the head"),
    Join(
        "50",
        "49",
        "drawn",
        "the tray spring seated in the tray: drawn rigid, so the tray rises into it as the sustain pedal "
        "lifts it, until step 4.3 compresses it",
    ),
    Join("50", "50A", "contact", "the tray spring seated in its punching"),
    Join("66", "65", "hinged", "the sostenuto rod in its bracket"),
    Join("65A", "65", "inlaid", "the blade set into the sostenuto rod"),
    Join("65", "65B", "inserted", "the sostenuto lever clamped on the rod"),
    Join("49A", "49", "inserted", "the end pin through the underlever tray"),
    # The strings and the plate.
    Join("64", "71", "inserted", "the tuning pin driven into the pinblock"),
    Join("64", "73", "inserted", "the tuning pin through its hole in the plate"),
    Join("63", "73", "inserted", "the agraffe's threaded shank screwed into its tapped hole in the plate's nose"),
    Join("62", "64", "drawn", "the string coiled round its tuning pin"),
    Join("62", "77", "drawn", "the string tied round its hitch pin"),
    Join("62", "62B", "inserted", "the rear felt woven through the strings"),
    Join("77", "73", "inserted", "the hitch pin driven into the plate"),
    Join("75", "73", "inserted", "the plate bolt through the plate's tail flange"),
    Join("75", "76", "inserted", "the plate bolt down the support dowel's bore"),
    Join("75", "81", "inserted", "the plate bolt through the soundboard, inside the dowel's hole"),
    Join("75", "100A", "inserted", "the plate bolt screwed into the inner rim"),
    Join("74", "73A", "inserted", "the nose bolt through its hole in the strut"),
    Join("74", "81", "inserted", "the nose bolt through its hole in the soundboard"),
    Join("74", "101", "inserted", "the nose bolt screwed into the beam"),
    Join("79", "80A", "inserted", "the bridge pin driven into the bridge cap"),
    Join("62", "79", "drawn", "the string turned round its bridge pins (drawn square, so its turns cut their corners)"),
    Join(
        "82",
        "81",
        "drawn",
        "the rib glued under the soundboard, flush at middle C's cut: drawn flat on top in plan, so across "
        "the slice it reaches up to 1.1 mm into the sloping board, until its remesh (#175) follows the board",
    ),
    Join("76", "100A", "inserted", "the plate support dowel set into the inner rim"),
    Join("76", "81", "inserted", "the plate support dowel through its hole in the soundboard"),
    # The lid and the music desk.
    Join("102D", "100", "inlaid", "the spine hinge's leaf and knuckle let into the outer rim's top"),
    Join("102E", "102", "inlaid", "the spine hinge's leaf let into the lid's underside"),
    Join("102D", "102", "inlaid", "the spine hinge's knuckle let into the lid's underside, under its overhang"),
    Join("102D", "102E", "hinged", "the spine hinge's knuckle round the pin both leaves turn on"),
    Join("108D", "102", "inlaid", "the lid prop's cups let into the lid's underside"),
    Join(
        "108B",
        "100",
        "drawn",
        "the lid prop's hinge bracket screwed to the outer rim's inside face: drawn straight, so its back "
        "cuts the rim's curve (a real one is scribed to it)",
    ),
    Join(
        "103",
        "100",
        "drawn",
        "the lid prop rail screwed to the outer rim's inside face: drawn straight, so its back cuts the "
        "rim's curve (a real one is scribed to it)",
    ),
    Join("107B", "106", "inlaid", "the music rack hinge's leaf let into the frame"),
    Join("107C", "106", "hinged", "the prop turning on its hinge's pin, screwed to the frame"),
    Join("107C", "107", "hinged", "the prop turning on its hinge's pin, screwed to the music rack"),
    Join("107A", "107", "inlaid", "the button set into the music rack"),
    # The pedals: each of the three (the damper pedal's parts by the section's numbers, the others'
    # with the pedal's place added, pedals.py) in the lyre box, and the damper pedal's trapwork.
    Join("88B", "87B", "notched", "the pedal rest felt inside the lyre box"),
    Join("88D", "87B", "inserted", "the pedal pins held in the lyre box"),
    *(
        join
        for s in ("", "-M", "-L")
        for join in (
            Join(f"88A{s}", "87B", "notched", "the pedal through its slot into the lyre box"),
            Join(f"88A{s}", "88", "notched", "the pedal through the pedal plate's slot"),
            Join("88D", f"88A{s}", "inserted", "the pedal pin through the pedal"),
            Join(f"88A{s}", f"88C{s}", "inlaid", "the boot on the pedal's end"),
            Join(f"89{s}", f"88C{s}", "inserted", "the pedal rod's foot in its boot"),
            Join(f"89{s}", "87E", "inserted", "the pedal rod through the guide rail"),
        )
    ),
    Join("90", "92", "notched", "the trapwork lever in the block's slot"),
    Join("92A", "92", "inserted", "the pivot pin through the trapwork block"),
    Join("92A", "90", "inserted", "the pivot pin through the trapwork lever"),
    Join("92A", "92B", "inserted", "the washer on the pivot pin"),
    Join("92B", "92", "notched", "the washer in the block's slot"),
    Join("92B", "90", "notched", "the washer against the lever, in the slot"),
    Join("90A", "1", "notched", "the trapwork spring seated in the key bed"),
    Join("90A", "90", "notched", "the trapwork spring seated in the lever"),
    Join("91", "1", "inserted", "the trapwork hook screwed into the key bed"),
    Join("91", "90", "inserted", "the trapwork hook through the lever"),
    Join("93", "1", "inserted", "the pitman dowel through its hole in the key bed"),
    Join("90-M", "92-M", "hinged", "the rocker's shaft turning in its brackets"),
    Join("93-M", "1", "inserted", "the sostenuto dowel through its hole in the key bed"),
    Join("90-L", "92-L", "hinged", "the soft pedal lever pinned in its block"),
    Join("93-L", "93A-L", "hinged", "the key frame shift crank pinned in its bracket"),
    Join("93-L", "1", "notched", "the shift crank's upright arm through its slot in the key bed"),
    Join("2A", "2B", "hinged", "the return spring pinned in its bracket"),
    Join("2A", "1", "notched", "the return spring's arm through its slot in the key bed"),
    # The legs.
    Join("96A", "96", "notched", "the wedge in the leg plate's dovetail"),
]


def joined(a: str, b: str) -> bool:
    """Whether two parts are a declared join."""
    return any({j.a, j.b} == {a, b} for j in JOINS)
