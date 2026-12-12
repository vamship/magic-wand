# Inference Application - Manual Tests

> **Version** 1 | **Updated** 2026-12-12 | **Draft**

## Overview

This document is the checklist for testing the inference application with a
real camera, a real wand and a real person, using the mock model. The
automated tests drive the whole journey with a fake camera and no browser
(`inference/tests/test_journey.py`); this checklist covers what they cannot:
how the pages look and feel, the sounds, the real camera and lighting, and
whether a newcomer can finish the journey unaided. It belongs to task INF-V2.
The results table is empty until the checklist has been run by hand.

## 1. How to use this checklist

- Run the application from the repository root with `uv run wand-infer serve`
  and open the printed address in a browser.
- Record each result in section 3 as `pass`, `fail` or `n/a`, and put a note
  under the table for anything that is not a plain pass. Each failure becomes
  a follow-up task in `tasks.md`.
- Step 11.1 is done by someone who has not seen the application, without help.
  Note where they hesitated.
- Note impressions of the theme, the effects and the sounds in section 4, so
  that the final choices can be made (`design.md` section 9).

| Run | Computer and OS | Camera | Browser | Date |
|---|---|---|---|---|
| macOS | | | | |
| Linux | | | | |

## 2. Steps

### The Gate

- **1.1** Start the application with the camera unplugged.
  Expect: It starts; the Gate says no seeing glass (camera) is found; Begin
  fails with a reason shown at the Gate and nothing else breaks.

- **1.2** Plug the camera in and press Look again.
  Expect: The camera is listed. The mock model is labelled as a mock and is
  preselected; an unusable model is greyed with its reason.

- **1.3** Press Begin the induction.
  Expect: The Wand Shop opens. The first press counts as the click that allows
  sound.

### The Wand Shop

- **2.1** Look at the shelf.
  Expect: One wand for each entry of `wands.yaml`, each with a ball in its
  color, its name and its description.

- **2.2** Choose a wand.
  Expect: It lights; Continue is enabled. Choosing another moves the light.

### The Attunement

- **3.1** Press Continue and hold the wand up where the camera sees it.
  Expect: A countdown of three seconds over the live view, then the picture
  freezes and shows through frosted tiles, with the wand where it was.

- **3.2** Look at the frosted picture.
  Expect: Fine tiles, with those near the wand's color glowing faintly.

- **3.3** Tap one tile of the wand.
  Expect: The tile is outlined in gold with a spark; Found moves to 20% and
  the page stays on the frosted picture.

- **3.4** Tap or drag across more tiles of the ball until Found is 100%.
  Expect: At the fifth tile the page goes on by itself to the picture with the
  wand in green. There is no count on the page.

- **3.5** Click on the ball five times.
  Expect: Alone moves 20% at a time; at 100% the meter is full and Continue
  is enabled.

- **3.6** Pose again with another object of the wand's color in view, and
  pick the wand's tiles.
  Expect: The picture shows the wand green and the other object red, and says
  something else shines like the wand; Alone stops at 80% however many clicks.

- **3.7** Click the red object, then the ball until Alone is full.
  Expect: The ranges narrow and the red region goes. For an object that is
  exactly the same color, it says to pose again.

### The Bonding

- **4.1** Press Continue, then Begin. Hold the wand still.
  Expect: The ring fills over about three and a half seconds and glows while
  the wand is seen; "Hold your wand still".

- **4.2** Move the wand in any pattern you like (a circle, side to side, a
  scribble).
  Expect: The message changes to move the wand any way you like; the ring
  fills over about five and a half seconds.

- **4.3** Repeat, but hold the wand still during the second step.
  Expect: A message that the movement was not clear, and a Try again button
  that repeats only the moving.

- **4.4** Hide the wand for three seconds during a step.
  Expect: "I cannot see your wand" and a Try again button.

- **4.5** Finish the bonding. Save a profile with a good name, then with the
  name `../x`.
  Expect: The first is kept; the second is refused with a reason. Steadiness
  and swiftness are shown.

### The Practice Hall

- **5.1** Draw in the air.
  Expect: A glowing trail follows the tip, mirrored as the view is, and fades
  over about a second and a half after the wand stops.

- **5.2** Choose a spell, then choose it again.
  Expect: Its guide pattern is drawn on the view, then removed.

- **5.3** Cast the chosen spell.
  Expect: The confidence of the attempt is shown, with the favored spell if it
  is another. No effect and no sound.

- **5.4** Move the strictness slider to both ends.
  Expect: The threshold shown changes, from lenient to strict.

### The Wand Shop

- **2.1** Choose a wand with no saved calibration. Expect: Only "Begin the
  attunement" is offered.
- **2.2** Finish both tunings, press "Keep these settings for this wand", then
  begin again and choose the same wand. Expect: It is marked "Attuned before"
  and the four ways on are offered.
- **2.3** Use it as it is. Expect: The Practice Hall, with the kept color and
  motion. Tune the color only: the Attunement, then the Practice Hall with the
  Bonding left out (and the other way round for the motion).
- **2.4** Register a new wand: pick each color. Expect: A name of a color word
  and a wood each time; "Suggest another" changes it; a name already used is
  refused with the reason; the new wand is on the shelf after a restart.

### The Spell Chamber

- **6.1** Press Go to the Spell Chamber and cast each spell.
  Expect: A recognized spell shows its sigil, name and confidence, the effect
  of its action and its sound.

- **6.1a** Draw a spell, stop, and move the wand again while the line fades.
  Expect: The path is drawn as in the Practice Hall; the old line keeps
  fading and is not brought back; the new movement draws a new line. Uncheck
  "Show the path of the wand": no path is drawn, and the choice is kept after
  leaving and coming back.

- **6.2** Cast a spell well, then sloppily.
  Expect: The sloppier cast is smaller and dimmer than the clean one.

- **6.3** Set strictness to the strict end and cast badly; set it to the
  lenient end and cast badly.
  Expect: Strict ignores the cast and only the ignored count rises; lenient
  recognizes it.

- **6.4** Press P, cast, press P again.
  Expect: While paused nothing is recognized and the button reads Resume.

- **6.5** Press M.
  Expect: The view shows the detection mask; M again returns the camera.

- **6.6** Try the Preview buttons, one for each spell.
  Expect: The effect and the sound play with no gesture.

- **6.7** Switch the mute off with the speaker button.
  Expect: No sound for any action, and Preview stays visual.

### Going back and forward

- **7.1** Click a reached star in the path; press Esc.
  Expect: The stage opens afresh; settings of other stages are kept; stars
  not yet reached are dim and cannot be clicked.

- **7.2** Go back to the Wand Shop and choose another wand.
  Expect: The later stages start afresh.

### Returning with a profile

- **8.1** End the journey, then at the Gate choose the saved profile and
  begin.
  Expect: The Practice Hall opens at once with the calibration of the
  profile; the detection works without a new attunement.

### The camera and the window

- **9.1** Unplug the camera during the Spell Chamber.
  Expect: A message says the camera failed; the Gate can be reached again.

- **9.2** Resize the browser window from wide to narrow.
  Expect: Nothing overlaps; the live view stays in proportion; the controls
  stay reachable.

- **9.3** Open the page in a second window.
  Expect: Both show the same stage and state.

### Performance

- **10.1** In the Spell Chamber, read the frame rate on the muted line while
  drawing a trail and an effect.
  Expect: Within a few frames a second of the camera's own rate (N3).

### A newcomer

- **11.1** Someone who has not seen the application completes the journey
  from the Gate to the first recognized spell, without help.
  Expect: They finish; note each place they hesitated.

## 3. Results

| Step | macOS | Linux |
|---|---|---|
| 1.1 to 1.3 | | |
| 2.1 to 2.2 | | |
| 3.1 to 3.7 | | |
| 4.1 to 4.5 | | |
| 5.1 to 5.4 | | |
| 6.1 to 6.7 | | |
| 7.1 to 7.2 | | |
| 8.1 | | |
| 9.1 to 9.3 | | |
| 10.1 (frames a second) | | |
| 11.1 | | |

## 4. Impressions

To be filled in during the run: the theme, each effect (sparkle, flash,
ripple) and each sound (chime, shimmer, whoosh, bell, spark), and what to
change. These notes feed the final choices of task INF-V3.
