"""The materials the section is drawn in: each one's colour (sRGB) and what it stands for.

For now these are only drawing colours, kept from the prototype so the materials read apart at a
glance. Later steps give them physical values (density, stiffness, damping) for the FEM.
"""

MATERIALS: dict[str, tuple[int, str]] = {
    "lacquer": (0x55504C, "the case's finish (painted or lacquered wood)"),
    "lacquer2": (0x6F6862, "the case's finish, a second shade to set parts apart"),
    "maple": (0xE2BF8C, "hard maple"),
    "maple_x": (0xC99E6A, "hard maple, the pinblock's alternate plies (laid across the others)"),
    "maple_lam": (0xD6B07E, "vertically laminated hard maple (the bridge's body)"),
    "maple_soft": (0xD9B07A, "soft maple"),
    "birch": (0xD1A773, "birch"),
    "spruce": (0xF2E1B0, "spruce"),
    "basswood": (0xEFD8A9, "basswood"),
    "beam": (0xC9B393, "the beams under the soundboard"),
    "iron": (0xC9A245, "the cast-iron plate"),
    "iron2": (0xB7B1A6, "grey metal (brackets and fittings)"),
    "steel": (0xA7AFB8, "steel"),
    "brass": (0xD5B057, "brass"),
    "lead": (0x7B7F86, "lead"),
    "felt": (0xEFE9DC, "wool felt"),
    "felt_red": (0xC4554A, "red felt or cloth"),
    "felt_green": (0x5D8E65, "green felt or cloth"),
    "cloth_red": (0xB54A43, "red woven cloth"),
    "leather": (0xA5714A, "leather"),
    "ivory": (0xFBFBF7, "the white keys' tops"),
    "ebony": (0x2A2622, "the black keys' tops"),
    "paper": (0xF4F0E6, "paper"),
    "rubber": (0x3A3838, "rubber"),
}
