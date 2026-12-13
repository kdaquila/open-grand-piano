# Milestone 2: the key, working

Middle C's key and everything it moves, working as one mechanism. The key is pressed slowly, never thrown: every part rests on what holds it at every depth, so a pose is a chain of contacts worked out in Python (`model/`), the same every time, and a slider can drive it like any other parameter. The collision check presses the key through its whole stroke.

## 2.1 The key and the action
- **The chain** (`model/action.py`): the key rocks on the balance rail's bearing; its capstan lifts the wippen, which turns on its centre pin at the back; the wippen carries the jack, just under the hammer's knuckle, and the repetition lever, whose cloth the knuckle rests on. Each body falls (or is pushed) until it meets what holds it: the wippen onto the capstan, the hammer onto the repetition lever or the jack, whichever is higher; the let-off button turns the jack forward by its tender, the drop screw turns the repetition lever down by its nose.
- **A slow press:** the repetition lever and the jack lift the hammer together; the drop screw stops the repetition lever near the end and the jack lifts the hammer alone, until its tender meets the let-off button and it trips out from under the knuckle. The hammer drops back onto the repetition lever, and the key goes on down to the front rail punching. After tripping, the jack's spring holds it against the knuckle's front.
- **The regulation, hardcoded** to Igrec's figures (*Pianos Inside Out*): key dip 10 mm at the touch point, 13 mm in from the key's front (pp. 165, 280); let-off 1.5 mm (p. 171); drop 1.5 mm (p. 173); aftertouch 1.0 mm (p. 173); the jack 0.1 mm under the knuckle at rest (p. 177); the shank rest felt 3 mm under the shank (p. 178); the backcheck 3 mm behind the hammer's tail at let-off (p. 368). The parts that set them are placed to meet them: the front rail's height, the capstan's place along the key, the let-off button, the drop screw and the backcheck.
- **Redrawn** (designs, round the knuckle where the hammer puts it): the wippen, its rail, flange and heel felt; the jack and tender, its regulating screw and button; the repetition lever, its post, spring, regulating screw and button, felt block and cloth; the let-off rail, screw and button; the hammer rail; the drop screw; the shank rest felt on its own rail; the capstan; the backcheck and its wire; the action bracket, beside middle C's note. The front rail is lower, so the punchings stop the key at its dip; the front key pin stands down to the key frame; the key end felt and the balance rail felt strip are trimmed to clear the key.
- **Pose:** a Key depth slider (0 to 10 mm, in a Pose folder at the top) presses the key; the hammer, drawn by the string path, swings where the action holds it. An Action view frames it. Every moving part rides rigidly on one body (key, wippen, jack, repetition lever, hammer), so Blender turns pivots live as the slider drags, with no rebuild; the check proves each posed part is its rest shape turned with its body. The shape sliders rebuild by themselves once they come to rest, and **Hide the case, lid, legs and floor** clears the view onto the action.
- **The check:** `uv run piano check` presses the key to a dozen depths, and either side of where the jack trips, and fails if a moving part overlaps anything but its joins.
- **The damper isn't lifted yet:** the key's tail rises towards the underlever but stops short of it. Step 2.2 makes the damper work.

**Acceptance checks**
- At the defaults the action meets the regulation: let-off, drop and aftertouch within 0.01 mm of the targets, blow distance 47 mm.
- At every string path parameter's minimum and maximum the action still solves, with let-off and drop met; where the capstan runs out of room under the wippen, the aftertouch grows instead.
- `uv run piano check` passes, through the stroke; `uv run piano section --selftest` passes.

## 2.2 The damper
- **The chain** (`model/damper.py`): a Steinway-style backaction (Igrec p. 74). The underlever is hinged at its back on a flange screwed to the underlever tray, which is hinged to the belly rail; it reaches forward over the key's tail. Its top flange is pinned to it and carries the damper wire, which runs straight up through its bushing in the guide rail (on the front belly rail), then bends to the head. The wire passes between middle C's unison and the next note's, so it lies off middle C's plane. The head's trichord wedge felts rest on the strings under the damper's weight.
- **A slow press:** the key's tail rises; its end felt meets the underlever with the hammer half way to the string; from there the underlever turns with the key and the damper rises straight up with the top flange. The key held down lifts it about 5.5 mm.
- **The regulation, hardcoded** to Igrec's figures: lifting starts at half the hammer's blow (pp. 74, 181); with the key held down the damper can still be lifted 2 mm by hand before the underlever meets the stop rail (1-3 mm, p. 178); the idle tray sits 2 mm under the underlever (p. 402); the wedges' tips just below the strings (p. 183); the felt 9.5 mm wide (Renner). The underlever is placed to meet the first, the stop rail the second.
- **Redrawn** (designs): the underlever, its lead and flange; the top flange, wire, wire screw and sostenuto tab (on the top flange; the rod catches it in 2.3); the guide rail and stop rail; the head and felts (the head a plain block over its felt, the owner's choice that the agent design it); the tray, its pin, felt, cushion, spring and punching, idle until 2.3. The damper's place along the string is still the damperAt parameter. The sostenuto rod and its bracket stay as ported until 2.3.
- **Bodies that lift:** the damper rises straight up, so the bodies (`model/mechanism.py`: the action's and the damper's) can lift as well as turn; Blender lifts the damper's pivot as the Key depth bar drags.
- **Views:** a **Damper** section view, and **3D: damper**, which shows the damper with the key, hammer and strings, the wire and wedges included.
- **The check:** the key pressed through its stroke now lifts the damper too, and nothing may overlap but the joins; the self-test checks every posed part, the damper's included.

**Acceptance checks**
- At the defaults the damper starts lifting with the hammer half way to the string, and has 2 mm of free play to the stop rail with the key held down.
- `uv run piano check` passes, through the stroke; `uv run piano section --selftest` passes.

## 2.3 The pedals
- Sustain (the underlever tray lifts every damper), sostenuto (its rod catches the tabs of dampers already up), una corda (the action shifts so the hammer misses a string), each with a slider in the Pose folder.

## Later
- The key's touch weight from the parts' masses and the lead (downweight, upweight), once the parts are sourced.
- Repetition: the key let up part way, the repetition lever lifting the hammer so the jack resets under the knuckle.
