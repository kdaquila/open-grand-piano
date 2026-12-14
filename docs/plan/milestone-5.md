# Milestone 5: the Piano tab, by part

Later: after step 1.5 (the keys). Recorded at the owner's request (2026-12-13); not planned in detail yet. With dozens of sliders across the Piano tab's folders, finding the ones that shape a given part is slow. This milestone makes the tab follow the selection.

## 5.1 The sliders that shape the selected part
- **Relevant first:** with a part selected (the Selected part panel already knows which), the geometry sliders that change it come first and stay enabled. Every other slider follows, greyed out.
- **An "Enable all" checkbox** turns every slider back on and restores the usual order. With nothing selected, the tab is as it is today.
- **Which sliders are relevant is worked out, not listed by hand:** build each slider at its minimum and maximum and see which parts change, as the self-test already does. The map is then kept with the drawing and rebuilt when the parameters change, so it can't go stale as parts are added.
- **To settle when planned:**
  - whether the sorting happens inside each folder or in one list across them;
  - whether the Pose sliders join in (they move parts without reshaping them);
  - whether a part's anchor counts, since moving it shifts the part without changing its shape.
