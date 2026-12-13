# RAPPID Marine Storm Valve - technical validation

31 checks: 23 PASS, 0 FAIL, 8 PENDING manufacturer data.

**Approval gate: NOT APPROVED.** The disc, hinge, seat, spindle interaction and flow direction are provisional until RAPPID_CAD_01 / RAPPID_SECTION_01 are supplied (brief accuracy_protocol.approval_gate).

This is a qualitative cinematic demonstration, not a validated CFD analysis or certified leakage test.

| Group | Check | Result | Detail |
|---|---|---|---|
| External | Hero silhouette vs ORIGINAL manufacturer photograph | PENDING | RAPPID_ORIGINAL_01 was not supplied. Compared only against the generated identity sheet (secondary reference): see deliverables/RAPPID_HERO_vs_SHEET.png. |
| External | Blue body colour | PENDING | sRGB (35, 62, 190) sampled from the identity sheet; re-sample from the original photograph. |
| External | Handwheel horizontal and centred on the spindle | PASS | rim normal (0.0, 0.0, 1.0), centre xy (0.0, 0.0) |
| External | Stem housing sections, spindle and hub coaxial | PASS | 5 parts on the Z axis |
| External | Flange axes perpendicular (horizontal = X, vertical = Z) | PASS | horizontal flange normal (1.0, 0.0, -0.0), vertical flange normal (0.0, 0.0, 1.0) |
| External | Bolt counts / flange dimensions | PENDING | 8-hole flanges are provisional (from the generated sheet, not certified). |
| External | No Racer assets | PASS | 0 names containing 'racer' |
| External | Physical body marking | PENDING | No marking modelled: verified casting/label artwork was not supplied (none invented). |
| Cinematic | Brand spelled RAPPID VALVES | PASS | RAPPID VALVES / OFFICIAL LOGO ARTWORK PENDING | ENGINEERED TO PREVENT BACKFLOW. |
| Cinematic | Official logo artwork | PENDING | RAPPID_LOGO_01 not supplied: end slate shows a labelled placeholder frame, the logo was not redrawn. |
| Mechanical | Handwheel, spindle and closing device never move | PASS | 11 objects x 90 frames; moved: none |
| Mechanical | Disc is a rigid rotation about the hinge axis (Y) only | PASS | hinge location constant, scale constant, X/Z rotation 0; disc parts parented rigidly to MSV_HINGE_01 |
| Mechanical | Disc travel within stops (0 deg seated .. open stop) | PASS | min 0.000 deg, max 68.000 deg (provisional open stop 68.0 deg) |
| Mechanical | Disc seated by frame 315 and held to 360 | PASS | first seated frame 315 |
| Mechanical | No disc intersection with body, elbow, bonnet, closing device or seat (seat contact only when closed) | PASS | 150 frames sampled; hits: none |
| Mechanical | Manual closing device disengaged | PASS | MSV_CLOSING_DEVICE_01 sits raised at the bonnet underside, above the disc's swept volume; handwheel motion NONE. |
| Mechanical | Flow direction | PENDING | Provisional: inlet = vertical connection, outlet = horizontal connection; swing disc hinged above the inlet seat. Needs RAPPID_SECTION_01 / CAD before approval. |
| Mechanical | Disc geometry and hinge axis | PENDING | Provisional: inlet = vertical connection, outlet = horizontal connection; swing disc hinged above the inlet seat. Needs RAPPID_SECTION_01 / CAD before approval. |
| Mechanical | Seat orientation | PENDING | Provisional: inlet = vertical connection, outlet = horizontal connection; swing disc hinged above the inlet seat. Needs RAPPID_SECTION_01 / CAD before approval. |
| Fluid | Tracers stay inside the sealed flow path (pipe/elbow/body interior) | PASS | 7800 tracer samples over 39 frames, 0 outside the 50 mm-radius domain |
| Fluid | Tracers never pass through the disc | PASS | frames with a tracer inside the disc: none |
| Fluid | No reverse through-flow past the seated disc | PASS | 0 tracer crossings of the seat plane (downstream -> upstream) after closure begins |
| Fluid | Forward flow continuous, then credible deceleration and reverse arrest | PASS | forward 0.3 m/s from frame 150-181, decelerates to 0 by 240; reverse peaks 0.1 m/s at 270 and is arrested at 315 when the disc seats. Qualitative only - not CFD. |
| Fluid | Water remains in both pipe sections after closure | PASS | both water volumes render at frame 340 |
| Fluid | No leakage / pressure claims | PASS | No gauges, readings or leakage figures appear anywhere in the film. |
| Cinematic | Exact runtime 450 frames @ 30 fps = 15.0 s | PASS | 1-450 @ 30 |
| Cinematic | Five shots on markers bound to CAM_01..CAM_05 | PASS | 1:CAM_01_HERO, 91:CAM_02_RIG, 181:CAM_03_PRESSURE, 271:CAM_04_DISC_MACRO, 361:CAM_05_FINAL |
| Cinematic | No camera collision with product geometry | PASS | closest camera-to-product distance 0.717 m |
| Cinematic | Product never mirrored, moved or rescaled | PASS | master empty static, positive scale; same orientation in every shot |
| Cinematic | Lighting constant across shots | PASS | no animated lights |
| Cinematic | Section reveal frames 111-130, cleared on the cut to the hero at 361 | PASS | SECTION_CUTTER_01 keys: clear to 110, enters 111, at the centre plane by 130, removed at 361 |
