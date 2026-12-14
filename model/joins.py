"""Where two parts are meant to occupy the same space: a pin driven into a rail, a screw in its part, a
hinge's two halves on one centre pin. The solids are plain prisms with no holes drilled, so these
pairs overlap in 3D; every other overlap fails the check (overlaps.py), and so does a join that no
longer overlaps.

Each join names its two parts by number and how they meet.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Join:
    a: str
    b: str
    how: str


JOINS: list[Join] = [
    # The case.
    Join("69B", "68", "let into a recess in the end block"),
    Join("69A", "69B", "the fallboard's pivot pin in its flange"),
    Join("69A", "69", "the pivot pin set into the fallboard's end"),
    Join("69A", "68", "the pivot pin in the flange's recess in the end block"),
    # The keys.
    Join("8", "6", "the balance pin driven into the balance rail"),
    Join("8", "2", "the balance pin driven through the balance rail into the key frame"),
    Join("8", "9", "the balance pin through the balance rail bearing"),
    Join("8", "15", "the balance pin in the key's balance hole"),
    Join("8", "19", "the balance pin through the key button"),
    Join("4", "3", "the front key pin driven into the front rail"),
    Join("4", "5", "the front key pin through the front rail punching"),
    Join("4", "5A", "the front key pin through the paper punchings"),
    Join("4", "15", "the front key pin in the key's front mortise"),
    Join("15A", "15", "the key lead set into the key"),
    Join("18", "15", "the front key bushing glued into the key's front mortise"),
    Join("20", "15", "the balance key bushing glued into the key's balance hole"),
    Join("21", "15", "the capstan screwed into the key"),
    Join("23", "15", "the backcheck wire screwed into the key"),
    # The action.
    Join("41", "25", "the let-off rail screwed to the action bracket"),
    Join("26", "25", "the wippen rail screwed to the action bracket"),
    Join("43", "25", "the hammer rail screwed to the action bracket"),
    Join("40", "25", "the shank rest rail screwed to the action bracket"),
    Join("42", "41", "the let-off screw through the let-off rail"),
    Join("42A", "42", "the let-off button on its screw"),
    Join("27", "26", "the wippen flange screwed to the wippen rail"),
    Join("28", "27", "the wippen hinged on its centre pin in the flange"),
    Join("30", "28", "the jack hinged on its centre pin in the wippen"),
    Join("31", "30", "the jack tender glued into the jack's toe"),
    Join("30", "35", "the jack through the window in the repetition lever"),
    Join("30", "39", "the jack through the window in the repetition lever's cloth"),
    Join("32", "28", "the jack regulating screw screwed into the wippen"),
    Join("32A", "32", "the jack regulating button on its screw"),
    Join("33", "28", "the spoon screwed into the wippen"),
    Join("35", "34", "the repetition lever hinged on its centre pin in the post"),
    Join("36", "35", "the regulating screw through the repetition lever"),
    Join("22", "23", "the backcheck on its wire"),
    Join("45", "44", "the drop screw through the hammer flange"),
    Join("46", "44", "the shank's yoke on the flange's centre pin"),
    Join("47", "46", "the knuckle glued under the shank"),
    Join("48", "46", "the shank's tenon in the head's mortise"),
    # The dampers.
    Join("53A", "53", "the lead set into the underlever"),
    Join("52", "53", "the underlever hinged on its centre pin in the flange"),
    Join("55", "54", "the damper wire screw in the top flange"),
    Join("58", "54", "the damper wire through the top flange"),
    Join("54", "53", "the top flange hinged on its pin to the underlever"),
    Join("56", "54", "the sostenuto tab pinned in the top flange's slot"),
    Join("58", "59", "the damper wire through its bushing in the guide rail"),
    Join("58", "60", "the damper wire screwed into the head"),
    Join("57", "84", "the damper stop rail screwed to the belly rail"),
    Join("50", "49", "the tray spring seated in the tray"),
    Join("50", "50A", "the tray spring seated in its punching"),
    Join("66", "65", "the sostenuto rod in its bracket"),
    Join("65A", "65", "the blade set into the sostenuto rod"),
    Join("65B", "65", "the sostenuto lever clamped on the rod"),
    Join("49A", "49", "the end pin through the underlever tray"),
    # The strings and the plate.
    Join("64", "71", "the tuning pin driven into the pinblock"),
    Join("64", "73", "the tuning pin through its hole in the plate"),
    Join("62", "64", "the string coiled round its tuning pin"),
    Join("62", "77", "the string tied round its hitch pin"),
    Join("62", "62B", "the rear felt woven through the strings"),
    Join("77", "73", "the hitch pin driven into the plate"),
    Join("75", "73", "the plate bolt through the plate's tail flange"),
    Join("75", "76", "the plate bolt down the support dowel's bore"),
    Join("75", "81", "the plate bolt through the soundboard, inside the dowel's hole"),
    Join("75", "100A", "the plate bolt screwed into the inner rim"),
    Join("74", "73A", "the nose bolt through its hole in the strut"),
    Join("74", "81", "the nose bolt through its hole in the soundboard"),
    Join("74", "101", "the nose bolt screwed into the beam"),
    Join("79", "80A", "the bridge pin driven into the bridge cap"),
    Join("62", "79", "the string turned round its bridge pins (drawn square, so its turns cut their corners)"),
    Join("82", "81", "the rib glued under the soundboard, flush at middle C's cut; let in a little where it slopes"),
    Join("76", "100A", "the plate support dowel set into the inner rim"),
    Join("76", "81", "the plate support dowel through its hole in the soundboard"),
    # The lid and the music desk.
    Join("102D", "100", "the spine hinge's leaf and knuckle let into the outer rim's top"),
    Join("102E", "102", "the spine hinge's leaf let into the lid's underside"),
    Join("102D", "102", "the spine hinge's knuckle let into the lid's underside, under its overhang"),
    Join("102D", "102E", "the spine hinge's knuckle round the pin both leaves turn on"),
    Join("108D", "102", "the lid prop's cups let into the lid's underside"),
    Join("108B", "100", "the lid prop's hinge bracket screwed into the outer rim's inside face"),
    Join("103", "100", "the lid prop rail screwed into the outer rim's inside face"),
    Join("107B", "106", "the music rack hinge screwed to the frame"),
    Join("107C", "106", "the prop's hinge screwed to the frame"),
    Join("107C", "107", "the prop's hinge screwed to the music rack"),
    Join("107A", "107", "the button set into the music rack"),
    # The pedals: each of the three (the damper pedal's parts by the section's numbers, the others'
    # with the pedal's place added, pedals.py) in the lyre box, and the damper pedal's trapwork.
    Join("87D", "87A", "the lyre brace bolted to the lyre post"),
    Join("88B", "87B", "the pedal rest felt inside the lyre box"),
    Join("88D", "87B", "the pedal pins held in the lyre box"),
    *(
        join
        for s in ("", "-M", "-L")
        for join in (
            Join(f"88A{s}", "87B", "the pedal through its slot into the lyre box"),
            Join(f"88A{s}", "88", "the pedal through the pedal plate's slot"),
            Join("88D", f"88A{s}", "the pedal pin through the pedal"),
            Join(f"88C{s}", f"88A{s}", "the boot on the pedal's end"),
            Join(f"89{s}", f"88C{s}", "the pedal rod's foot in its boot"),
            Join(f"89{s}", "87E", "the pedal rod through the guide rail"),
        )
    ),
    Join("90", "92", "the trapwork lever in the block's slot"),
    Join("92A", "92", "the pivot pin through the trapwork block"),
    Join("92A", "90", "the pivot pin through the trapwork lever"),
    Join("92B", "92A", "the washer on the pivot pin"),
    Join("92B", "92", "the washer in the block's slot"),
    Join("92B", "90", "the washer against the lever, in the slot"),
    Join("90A", "1", "the trapwork spring seated in the key bed"),
    Join("90A", "90", "the trapwork spring seated in the lever"),
    Join("91", "1", "the trapwork hook screwed into the key bed"),
    Join("91", "90", "the trapwork hook through the lever"),
    Join("93", "1", "the pitman dowel through its hole in the key bed"),
    Join("90-M", "92-M", "the rocker's shaft turning in its brackets"),
    Join("93-M", "1", "the sostenuto dowel through its hole in the key bed"),
    Join("90-L", "92-L", "the soft pedal lever pinned in its block"),
    Join("93-L", "93A-L", "the key frame shift crank pinned in its bracket"),
    Join("93-L", "1", "the shift crank's upright arm through its slot in the key bed"),
    Join("2A", "2B", "the return spring pinned in its bracket"),
    Join("2A", "1", "the return spring's arm through its slot in the key bed"),
    # The legs.
    Join("96A", "96", "the wedge in the leg plate's dovetail"),
    Join("96A", "95A", "the wedge against the leg top"),
    Join("96A", "95B", "the wedge against the leg-top block"),
]


def joined(a: str, b: str) -> bool:
    """Whether two parts are a declared join."""
    return any({j.a, j.b} == {a, b} for j in JOINS)
