"""Where two parts are meant to meet: a pin driven into a rail, a screw in its part, a hinge's two halves on one
centre pin, a key resting on its bearing. Any other overlap between two parts is a failure, and so is a join
whose parts no longer meet. The exact check on the CAD solids (cad/overlaps.py, #406) reads them, at rest and
in every pose (poses.py), for the parts in CAD; joins with a part not yet in CAD wait for it.

Each join names its two parts by number (the same number twice: two solids of one part), its kind, and how
they meet. The kind (FIT) says how far apart the two may stand and still meet, and how deep they may overlap:
an overlap's depth is its mean thickness, twice its volume over its surface's area (exact for a thin slab or
tube, as a seated pin's interference or a felt's crush makes). On exact solids every hole, recess, notch and
slot is cut, so each kind is one of two fits:

- **Touching** (they meet within TOUCH, 0.01 mm, and overlap no deeper than CONTACT_DEPTH, 0.5 mm):
  - **contact:** screwed, bolted or glued face to face, seated, clamped or resting against; the depth is a
    felt's or cloth's crush, or a wire bearing on its round.
  - **inlaid:** let into, set into or glued into its recess in the host: a lead, a bushing, a hinge's leaf,
    the shank's tenon.
- **Seated** (they meet within CLEARANCE, 1.0 mm, a clearance fit's gap, and overlap no deeper than
  CONTACT_DEPTH, a driven pin's or a screw thread's interference):
  - **inserted:** a pin, screw, bolt, wire, rod or dowel (a, always the first) driven, screwed or passed into
    or through its hole in the host (b).
  - **hinged:** two parts turning on one centre pin, which isn't a part: the fork's cheeks either side of the
    flange, their bushings round the pin.
  - **notched:** one part in a notch, slot, window or pocket cut in the other.
- **drawn:** an overlap on purpose, its reason in `how` (a string drawn straight where it coils round its
  pin): they must meet within TOUCH, and may overlap any depth.
"""

from dataclasses import dataclass
from typing import Literal

Kind = Literal["inserted", "inlaid", "hinged", "contact", "notched", "drawn"]
CONTACT_DEPTH = 0.5  # mm: how deep a join's parts may overlap (the agent's design, step 4.1a; kept for #406)
TOUCH = 0.01  # mm: two solids this close touch (the agent's design, #406)
CLEARANCE = 1.0  # mm: a seated part's gap in its hole, slot or hinge, at the most (the agent's design, #406)
# Each kind's fit: how far apart its parts may stand and still meet, and how deep they may overlap (mm).
FIT: dict[Kind, tuple[float, float]] = {
    "contact": (TOUCH, CONTACT_DEPTH),
    "inlaid": (TOUCH, CONTACT_DEPTH),
    "inserted": (CLEARANCE, CONTACT_DEPTH),
    "hinged": (CLEARANCE, CONTACT_DEPTH),
    "notched": (CLEARANCE, CONTACT_DEPTH),
    "drawn": (TOUCH, float("inf")),
}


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
    Join("22", "22", "contact", "the backcheck's leather and felt cushion glued to each other and to its block"),
    Join("44", "43", "contact", "the hammer flange's foot screwed down on the hammer rail"),
    Join("44B", "44", "inserted", "the flange screw down through the flange's foot, its head in the foot's recess"),
    Join("44B", "43", "inserted", "the flange screw into the hammer rail"),
    Join("45", "44", "inserted", "the drop screw through the hammer flange"),
    Join("46", "44", "hinged", "the shank's yoke on the flange's centre pin"),
    Join("44A", "44", "inserted", "the hammer's centre pin driven into the flange's tongue"),
    Join("44A", "46A", "inserted", "the hammer's centre pin in the shank's bushings, which turn on it"),
    Join("46A", "46", "inlaid", "a cloth bushing glued into each arm of the shank's fork"),
    Join("47C", "46", "inlaid", "the knuckle's strip glued into its groove under the shank"),
    Join("47C", "47A", "inlaid", "the strip glued into the knuckle's core"),
    Join("47C", "47B", "inlaid", "the strip through the knuckle's covering"),
    Join("47B", "47A", "contact", "the covering glued round the knuckle's core"),
    Join("46", "48", "inlaid", "the shank's round tenon in the head's bore"),
    Join("48B", "48", "inserted", "the head pin through the hammer head"),
    Join("48B", "46", "inserted", "the head pin through the shank's tenon"),
    Join("48A", "48", "contact", "the hammer felt glued round the head's end"),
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
    Join(
        "71", "73", "contact", "the pinblock under the web, behind the front flange, its rear flat on the plate's lip"
    ),
    Join(
        "63",
        "73",
        "inserted",
        "the agraffe's threaded shank screwed into its tapped hole in the plate's ridge (a seat: the shank's "
        "own diameter), its collar on its seat",
    ),
    Join("62", "64", "contact", "the string coiled round its tuning pin, its end in the pin's eye"),
    Join("62", "73", "contact", "the string's eye and twist resting on the plate"),
    Join("62", "77", "contact", "the string's eye wrapped round its hitch pin"),
    Join("62", "62B", "contact", "the rear felt woven over and under the strings, touching each"),
    Join("62", "62A", "contact", "the string wrapping the understring felt over the counter-bearing"),
    Join("77", "73", "inserted", "the hitch pin driven into its hole in the plate (a seat: the pin's own diameter)"),
    Join(
        "62A",
        "73",
        "contact",
        "the understring felt lying on the plate's bank, over its rounded top edge (the counter-bearing)",
    ),
    Join("75", "73", "inserted", "the plate bolt through a boss on the plate's rim flange"),
    Join("75", "76", "inserted", "the plate bolt down the support dowel's bore"),
    Join("75", "100A", "inserted", "the plate bolt screwed into the inner rim"),
    Join("74", "73", "inserted", "the nose bolt through its hole in a boss on the plate"),
    # No join between the nose bolt (74) and the soundboard (81): its hole there is wide, so they never touch.
    Join("74", "101", "inserted", "the nose bolt screwed into the beam"),
    Join("75A", "73", "inserted", "the front edge bolt through its hole in a boss behind the plate's front flange"),
    Join("75A", "71", "inserted", "the front edge bolt screwed into the pinblock"),
    Join("75B", "73", "contact", "the web screw's head flush in its countersink in the plate's web"),
    Join("75B", "71", "inserted", "the web screw screwed into the pinblock"),
    Join("76", "73", "contact", "the plate's rim flange resting on the support dowel"),
    Join("79", "80", "inserted", "the bridge pin seated in its hole, bored in the bridge's top at its lean"),
    Join("80", "81", "contact", "the bridge glued on the soundboard's top (measured once the soundboard is CAD, #324)"),
    Join("62", "79", "contact", "the string bent round its two bridge pins, bearing on their sides"),
    Join("62", "80", "contact", "the string resting on the bridge's land, near each of its pins"),
    Join("62", "63", "contact", "the string bearing on the top of its agraffe hole"),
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


def join_of(a: str, b: str, joins: list[Join] | None = None) -> Join | None:
    """The join two parts (by number) are declared as, if any (of joins, JOINS if None)."""
    return next((j for j in (JOINS if joins is None else joins) if {j.a, j.b} == {a, b}), None)
