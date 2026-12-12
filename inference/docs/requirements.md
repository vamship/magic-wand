# Inference Application - Requirements

> **Version** 4 | **Updated** 2026-12-12 | **Draft**

## 1. Overview

This document lists what the inference application must do (functional
requirements R1 to R8) and the qualities it must have (N1 to N7). After
reading it you will know what the application is for, what a user can do with
it, and which requirement IDs the design and task documents refer to.

The inference application (`wand-infer`) recognizes spells live, and presents
itself as the induction of a wizard. The wizard chooses a wand, shows it to
the camera so that the application learns its color, bonds with it by
holding it still and then moving it so that the application learns how the
wand rests and moves,
practices, and then casts spells. Induction is the calibration, told as a
story. Casting is the pipeline of `docs/architecture.md` section 2.1: the
application finds the wand, cuts its motion into gestures, classifies each
gesture with a trained classifier, and shows the spell and how confident the
classifier is. A gesture the classifier is not sure about is ignored.

The application recognizes; it does not train and it does not record. Vision,
motion detection, normalization and classification come from the shared
library, so the code that runs live is the code that produced the training
data and the training results.

Priorities: P1 is needed for the first release, P2 is wanted and can follow.
Requirements without a mark are P1. The wizarding theme (R7) is P2, and the
challenge game of section 5 is a later iteration.

## 2. Definitions

Terms used across the project (gesture, tip, label, classifier, confidence
threshold, calibration, idle, motion, model id and others) are defined in
`docs/glossary.md`. Terms specific to this document:

- **Induction**: the sequence of stages that calibrates the application for
  one wizard, one wand and one camera and room: the Wand Shop, the Attunement,
  the Bonding and the Practice Hall.
- **Stage**: one step of the journey. The stages are the Gate (setup), the
  Wand Shop, the Attunement, the Bonding, the Practice Hall and the
  Spell Chamber (casting).
- **Wand**: a choice in the Wand Shop. Each wand is a ball of one color and
  gives the starting vision settings for that color.
- **Spell pattern**: the reference path of a spell, shown as a guide.
- **Strictness**: a setting from lenient to strict that sets the confidence
  threshold. A stricter setting ignores more gestures and gives fewer false
  spells.
- **Mock model**: a stand-in classifier that matches gestures against the
  spell patterns, used to try the whole workflow before a trained model
  exists.
- **Profile**: a saved calibration (vision and motion settings) for a camera,
  room and lighting, in `config/profiles/`.
- **Result**: the outcome for one gesture or one discarded motion. It is one
  of three kinds: *recognized* (confidence at or above the threshold),
  *ignored* (below it) or *discarded* (the motion was not a valid gesture, so
  it was never classified).

## 3. Functional Requirements

### R1. The Gate (setup)
- R1.1 Before the journey, the user chooses a camera and a model. The
  application lists the cameras it finds and the models in the models folder
  (with family, id, labels and the test accuracy recorded in the model), and
  always offers the mock model, marked as a mock.
- R1.2 A model that cannot be used is listed with the reason, and cannot be
  chosen: unknown format, unreadable files, or normalization settings or
  version that differ from the library's.
- R1.3 The user can instead choose a saved profile, which skips the Wand Shop,
  the Attunement and the Bonding and goes to the Practice Hall.
- R1.4 Defaults for the camera, model and profile can be set in the
  configuration or on the command line.
- R1.5 The application reports the mode (resolution and frame rate) the
  camera actually delivers, and warns when it differs from the request.
- R1.6 The camera and model cannot change after the journey has begun. The user
  returns to the Gate, which ends it, to change them.

### R2. The Wand Shop
- R2.1 The wizard sees the available wands, each with a name, a picture of its
  ball in its color and a short description, and chooses one.
- R2.2 The wands and their starting vision settings are set in a
  configuration file. Choosing a wand loads its starting settings.
- R2.3 A wand has a saved calibration (its color and its motion settings) once
  the wizard has kept one. Choosing a wand loads both when they exist, and the
  wand shows that it has them.
- R2.4 After choosing a wand, the wizard chooses what to do with its
  calibration: use it as it is and go to the Practice Hall (when it has one),
  tune the color again, tune the motion again, or tune both. A wand with no
  saved calibration is tuned in both.
- R2.5 The wizard can keep the current color and motion settings for the
  chosen wand, overwriting what was kept before, once they have tuned them.
  Nothing is kept without the wizard asking.
- R2.6 The wizard can register a new wand: they choose its ball color from
  pink, blue, orange, yellow and green, and the application suggests a name
  made of a color word and a kind of wood, chosen at random, which the wizard
  can change or have suggested again. A new wand has the starting settings of
  its color and is kept between runs. Names are unique.

### R3. The Attunement (color calibration)
- R3.1 The wizard is asked to pose in front of the camera with the chosen wand.
  After a countdown the view freezes.
- R3.2 The frozen view is shown through frosted glass: the camera's still
  picture split into tiles of one averaged color each, in the same places as
  in the picture, fine ones. The wizard taps,
  or drags across, the tiles that show their wand, and the colors of those
  tiles are the first samples of the calibration. Tiles near the chosen
  wand's color are hinted gently.
- R3.3 One tile is not enough to find the wand: the application goes on to the
  next step on its own once five tiles with a usable color have been picked,
  and not before. A percentage (Found) shows how far the finding is, without
  a count.
- R3.4 The wizard then tunes the result. The part of the picture the
  application takes for the wand is highlighted, and every other region it
  takes for the wand is marked apart. Clicking the ball adds to the
  calibration; clicking a marked region tells the application that it is not
  the wand, and the calibration is narrowed to drop it. Each click gives
  immediate feedback. The application goes on on its own once five clicks
  have been made and no other region is marked; a percentage (Alone) shows
  how far the tuning is. Tuning may begin with no region marked, in which
  case the clicks confirm the ball.
- R3.5 If a marked region cannot be dropped without losing the ball (its
  color is the same in this light), the application says so in the story's
  words and suggests posing again against another background.
- R3.6 A meter of two parts, the wand found and the wand alone, fills as the
  calibration becomes good. The attunement is complete when the meter is full,
  and the wizard cannot go on before. The attunement does not test live
  detection; the Bonding measures the wand's movement (R4).
- R3.7 The wizard can pose again at any time, which discards the picks and
  clicks.
- R3.8 The result is vision settings, derived by the shared color calibrator.

### R4. The Bonding (motion calibration)
- R4.1 The wizard is asked to hold the wand still for a few seconds. The
  application measures how still the tip is.
- R4.2 The wizard is then asked to move the wand for a few seconds, in any
  pattern they like. The application measures the tip's speed. No orb or path
  is shown, and no particular movement is asked for.
- R4.3 The wizard sees the progress of each step and whether the wand is seen.
- R4.4 A step that cannot finish (no wand found, or too little movement) says
  why and can be repeated.
- R4.5 The result is motion settings, derived by the shared motion
  calibrator, and shown to the wizard in the story's words.
- R4.6 The wizard can save the finished calibration as a profile under a name
  they give.

### R5. The Practice Hall
- R5.1 The wizard can draw with the wand. The path of the tip is drawn on the
  live view as a glowing trail. When the wand stops moving, that stroke fades
  away on its own, and moving the wand again starts a new stroke and does not
  bring the fading one back.
- R5.2 A list of the spells of the chosen model is shown, each with its
  pattern. Choosing one shows its pattern as a guide on the view.
- R5.3 While a spell is chosen, each gesture the wizard finishes is classified
  and the application shows the confidence given to the chosen spell, so the
  wizard sees how well they draw it. No effect or sound is played.
- R5.4 The wizard can set the strictness, and sees the confidence threshold it
  gives. The strictness set here applies to casting.
- R5.5 The wizard can practice as long as they like, and moves on to the Spell
  Chamber when they choose.

### R6. The Spell Chamber (casting)
- R6.1 During casting, every frame goes through vision, motion detection,
  normalization and classification, in that order, using the shared library.
  Each valid gesture is classified once, as soon as motion detection reports
  it, and never delays the processing of the frames that follow.
- R6.2 A recognized gesture shows the spell: its display name, its sigil (the
  spell's pattern as an icon) and its confidence as a number. The confidence
  is also shown visually: the higher it is, the brighter the sigil glows and
  the larger the sigil is.
- R6.3 A recognized gesture also performs the action configured for its spell
  in `config/actions.yaml`: a visual effect on the live view and a sound.
- R6.4 A gesture that is ignored, or a motion that is discarded, causes no
  effect, no sound and no message about the spell. The application keeps a
  small count of ignored gestures in view of the strictness setting.
- R6.5 A history shows the most recent recognized spells, each with its sigil
  and confidence. The number of entries is configurable.
- R6.6 The strictness can be changed during casting, and applies to the next
  gesture. The change lasts until the application stops and is not written to a
  file.
- R6.6a The wizard can show the path of the wand in the same way as in the
  Practice Hall, and turn it off with a checkbox. It is on to begin with, and
  the choice is remembered.
- R6.7 The wizard can pause and resume casting. While paused the live view
  continues and motion is ignored.
- R6.8 The live view shows the camera image, mirrored by default like a
  mirror, with the tip marked and the motion state (moving or idle). The
  frame rate and the time taken to classify the latest gesture are shown, in
  a place that does not distract.
- R6.9 Gestures are classified from the positions as the camera saw them. The
  mirrored live view affects only what the user sees.
- R6.10 The wizard can go back to any earlier stage, or to the Gate, from the
  navigation (R7.3).

### R7. The wizarding theme (P2)
- R7.1 The interface has a wizarding theme: a dark, candle-lit palette with
  gold accents, a serif display font and a body font in keeping with it, and
  icons of wands, stars, scrolls and similar objects. The theme is applied in
  every stage.
- R7.2 Texts speak in the story's voice (for example "Hold your wand where I
  can see it"), and say plainly what is wrong when something fails.
- R7.3 A navigation shows the stages as a path with the current one marked.
  Stages already reached can be revisited; later ones are locked until
  reached.
- R7.4 The theme uses no names, logos or images protected as someone's
  trademark, apart from the spell names that already are the labels.
- R7.5 Text stays readable against its background in every stage.

### R8. Commands, configuration and robustness
- R8.1 `wand-infer serve` starts the application, which the user works with
  in a browser.
- R8.2 `wand-infer models` lists the models and whether each is usable, with
  no camera and no browser.
- R8.3 `wand-infer replay` runs the recognition pipeline on a video file with
  a model and a profile and prints every result, so that a recording can be
  checked with no camera and no browser.
- R8.4 `wand-infer patterns build` derives the spell patterns from the
  training data and writes the patterns file that the mock model and the
  Practice Hall use.
- R8.5 Application settings are in `config/inference.yaml`, which an
  `inference.local.yaml` can override per machine. The wands, the actions and
  the strictness are in their own files.
- R8.6 If the camera cannot be opened or stops delivering frames, the
  application shows the reason and stays up. The user can choose another
  camera or try again.
- R8.7 An invalid configuration file stops the start with a message naming the
  file and the key.
- R8.8 The application listens only on the user's own computer.

## 4. Non-Functional Requirements

- N1. **Shared code**: the application contains no private copy of vision,
  motion detection, normalization, calibration or classifier code (the mock
  model is the one classifier it defines). It uses `wand-core`.
- N2. **Latency**: the action of a recognized gesture starts within 100 ms of
  motion detection reporting the gesture, on a typical laptop. The time motion
  detection itself waits to be sure the gesture ended (`endHoldS`) is not
  counted.
- N3. **Frame rate**: processing keeps up with a camera delivering 640x480 at
  30 frames per second on a typical laptop, and the live view
  runs at that rate.
- N4. **Platform**: macOS and Linux. Windows is best effort and untested.
- N5. **Offline testability**: the pipeline and every stage can be tested with
  video files, synthetic frames and positions, and a fake classifier, with no
  camera and no browser.
- N6. **Light installation**: the application runs without the training
  package and without a neural network library (`docs/architecture.md`,
  section 4.4). The tool that builds the spell patterns may need more, and
  only that tool.
- N7. **Nothing recorded**: a run writes no video, positions or results to
  disk. The only file it writes is a profile, and only when the wizard saves
  one.

## 5. Later iteration

Not part of the first release. It is written here so that the first release
does not make it hard.

- **The spell challenge.** The application shows the wizard a spell and a
  timer. The wizard performs the spell before the timer ends. A correct
  gesture scores points: more for a higher confidence and more for more time
  left. A spell not performed in time loses points. The challenge uses the
  results of the Spell Chamber (spell and confidence) and needs nothing from
  vision or motion detection that casting does not already have.
