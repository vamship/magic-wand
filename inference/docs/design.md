# Inference Application - Design

> **Version** 4 | **Updated** 2026-12-12 | **Draft**

## 1. Overview

This document describes how the inference application works. It starts with
the system and its components, then shows the flows through them (the journey
of a wizard, the stages that calibrate, and casting), then describes how each
component works and what it exchanges with the others. It ends with the
interfaces, the data the application reads and writes, and how it is tested.
After reading it you will know how a frame becomes a spell, how the wizard's
induction calibrates the application, which component does what, and how the
wizarding theme is applied.

Requirement IDs (R1.1, N1, ...) refer to `requirements.md`. Related documents:
`docs/architecture.md` (system context), `lib/docs/design.md` (the shared
components) and `data-collection/docs/design.md` (whose structure this
application follows).

The design faces four problems:

- **Live gestures must look like training gestures.** The application runs the
  library's tracker, segmenter and normalizer with calibrated settings, and
  loads the classifier through the library, which refuses a model whose
  normalization differs.
- **Calibration must be something people finish.** The library already
  derives vision settings from clicks on the ball and motion settings from a
  measurement of stillness and movement. The induction wraps each in a short
  game with a visible goal, so that a wizard who knows nothing about color
  ranges or speed thresholds still ends with good settings.
- **Frames must never wait for the classifier.** Classification runs on a
  worker thread of its own, and the frame loop only hands over the gesture.
- **A wrong guess must not trigger a spell.** Only a confidence at or above a
  threshold, set by the strictness, makes a spell; everything else is ignored.

A model may not exist yet. A mock model, which matches gestures against the
spell patterns, lets the whole journey be tried first (section 4.8).

## 2. System Architecture

### 2.1 The system at a glance

The application runs on the user's machine. The user works in a browser; the
application reads the camera, loads a model, and reads the shared
configuration. It writes a profile when the wizard asks, and nothing else.

```text
 +------+ commands      +-------------------+ frames +--------+
 | User |-------------->|                   |<-------| Camera |
 |      |<--------------|     Inference     |        +--------+
 +------+ live video,   |        App        |
          orb, results, |                   |<--- models/, config/
          effects, sound+-------------------+     profiles written on request
```

### 2.2 Components

The application is a single Python program with a browser front end, built
from ten components. It follows the structure of the data collection
application, so the two behave alike.

```text
 +-------------------------------- Browser -------------------------------+
 |                                 Web UI                                 |
 +------------+---------------------^----------------------^--------------+
              | HTTP requests       | live video           | events
 +------------v---------------------+----------------------+--------------+
 |                          Application Server                            |
 +-----+-----------------+------------------+------------------+----------+
       |                 |                  |                  |
       v                 v                  v                  v
 +-----------+    +-------------+     +-----------+      +-----------+
 |    Run    |    |  Induction  |     |  Action   |      |  Spell    |
 |  Service  |    |   Service   |     |  Trigger  |      |   Book    |
 +-----+-----+    +------+------+     +-----^-----+      +-----+-----+
       |                 |                  | results          |
       v                 | frames,          |            patterns,
 +-----------+  gesture  | settings   +-----+-----+      mock classifier
 |  Capture  |-----------+----------->| Recognizer|<----------+
 |  Engine   |                        | (Normal-  |
 | (Detector)|                        | izer,     |
 +-----+-----+                        | Classifier)
       |                              +-----------+
    Camera

 +------------------------------------------------------------------------+
 |  Application State (shared by all components; drives the Web UI; 4.3)  |
 +------------------------------------------------------------------------+
```

- **Web UI**: the pages the user sees, in the wizarding theme: one page for
  each stage of the journey.
- **Application Server**: the web server; connects the Web UI to the
  services.
- **Application State**: the single record of what the application is doing
  now (stage, settings, calibration progress, strictness, results). Every
  component can read it, each field has one writer, and the Web UI is updated
  from it.
- **Run Service**: lists cameras, models, profiles and wands; begins and ends
  the journey (loads the model; the camera is already open, see 4.4);
  pauses and resumes casting; sends each gesture's prediction to the right
  place for the stage.
- **Induction Service**: the Wand Shop, the Attunement, the Bonding
  and the Practice Hall. It owns the settings that the induction produces.
- **Capture Engine**: owns the camera and the frame loop. It runs the
  **Detector** on every frame.
- **Detector**: the tracker and segmenter of the library, chained. It turns a
  frame into a tip detection, a motion reading and, when a gesture ends, a
  gesture or a discard reason. It has no camera and no thread, so it also runs
  on a video file.
- **Recognizer**: the normalizer and the loaded classifier, on a worker
  thread. It turns a gesture into a prediction.
- **Spell Book**: the spell patterns and the mock model that matches gestures
  against them.
- **Action Trigger**: applies the strictness, resolves the action from
  `config/actions.yaml`, keeps the history of recognized spells and announces
  each to the Web UI.

The application does not use a shared capture loop from the library. The
library never opens a camera (`docs/architecture.md`, section 4.6), and this
engine needs no frame buffer or clips, so it is smaller than the data
collection engine.

## 3. System Flow

### 3.1 The journey

```text
 Gate --> Wand Shop --> Attunement --> Bonding --> Practice Hall
  |                                                            |  ^
  | returning wizard: saved profile --------------------------+  | continue
  |                                                               v
  +---------------------------------------------------------> Spell Chamber
```

| Stage | What happens | Produces |
|---|---|---|
| Gate | Choose camera and model, or a saved profile | Camera, model |
| Wand Shop | Choose a wand | Starting vision settings |
| Attunement | Pose, click on the ball, confirm live | Vision settings |
| Bonding | Hold the wand still, then move it any way | Motion |
| Practice Hall | Draw freely, study patterns, set strictness | Strictness |
| Spell Chamber | Cast spells; recognized ones show and act | Results |

1. The Gate starts the journey. The Run Service loads the model, opens the
   camera and starts the Capture Engine, which tracks the ball from then on.
   Any failure is shown at the Gate with its reason and nothing stays open.
2. A returning wizard who picks a profile gets its settings and goes straight
   to the Practice Hall; the three calibration stages count as reached.
3. Each calibration stage ends when its goal is met (sections 3.3 and 3.4).
   The wizard can save the finished calibration as a profile.
4. The Practice Hall has no goal. The wizard moves on when ready.
5. Casting runs until the wizard stops. Pause switches the segmenter off.
6. The navigation (section 4.1) lets the wizard go back to any stage reached.
   Going back to a calibration stage starts it afresh and keeps the other
   settings; going back to the Gate ends the journey and closes the camera.

The stages are the values of the state's Journey field. The Capture Engine
works in one of two modes: **track**, in which the segmenter is off and only
the tip is followed (Gate, Wand Shop, Attunement, Bonding, and a
paused Spell Chamber), and **detect**, in which gestures are cut and sent to
the Recognizer (Practice Hall and Spell Chamber).

### 3.1a The Wand Shop

A wand is a name, a ball color and, once the wizard keeps one, a saved
calibration: the vision and motion settings, in the profile file named by the
wand's id (`config/profiles/<id>.yaml`, the format data collection reads).

1. **Choosing.** Choosing a wand loads its saved calibration when the profile
   exists (the settings' sources are `profile:<id>`), and otherwise its color's
   starting vision settings and the default motion settings. The shelf shows
   which wands have a saved calibration.
2. **Routing.** After choosing, the page offers: **Use it as it is** (only for
   a wand with a saved calibration; goes to the Practice Hall), **Tune the
   color**, **Tune the motion** and **Tune both**. Each tuning choice sets the
   route, which the Run Service keeps: the Attunement is visited when the color
   is to be tuned, the Bonding when the motion is, and `advance` goes to the
   next stage on the route and then to the Practice Hall. Stages that are not
   on the route are not reached, so their stars stay dim. A wand with no saved
   calibration offers only Tune both.
3. **Keeping.** The Attunement and Bonding pages (when finished) and the
   Practice Hall have a button **Keep these settings for this wand**, which
   saves the vision and motion settings in force as the wand's profile,
   overwriting it. Saving under another name stays on the Bonding page.
4. **Registering.** The shelf has **Register a new wand**: five color swatches
   (pink, blue, orange, yellow, green), a name box filled with a suggestion
   and a button to suggest another. The suggestion is a color word and a wood,
   picked at random:

| Color | Words | Starting hue (of 180) |
|---|---|---|
| pink | Rose, Blush, Peony, Coral | 168 |
| blue | Azure, Sapphire, Cobalt, Indigo | 110 |
| orange | Ember, Amber, Marigold, Copper | 15 |
| yellow | Sunbeam, Saffron, Citrine, Honey | 27 |
| green | Verdant, Emerald, Moss, Jade | 60 |

   The woods are Oak, Willow, Elm, Ash, Birch, Holly, Yew, Rowan, Cedar and
   Hazel. The id is the name in lower case with dashes. A name already used
   (by any wand, built in or registered) is refused with a reason. The wand is
   written to `config/wands.local.yaml` (not in git) and shown on the shelf at
   once.

### 3.2 Recognizing a gesture

```text
 Camera --frame--> Detector -----------------------------> live view
                   (Tracker, Segmenter)   tip, speed,      (mirrored copy)
                       |                  moving or idle
                       | gesture, or discard reason
                       v
                  Recognizer ---- prediction ---> Run Service
                  (Normalizer,                        |
                   Classifier)           Practice Hall | Spell Chamber
                                                |     |
                                                v     v
                                         Induction   Action Trigger
                                         Service        |
                                     (confidence of     v
                                      chosen spell)  Web UI: sigil, effect,
                                                          sound, history
```

1. The Capture Engine grabs a frame with a timestamp and passes it to the
   Detector. The Detector returns the tip detection, the motion reading, and
   a finished gesture or a discard reason when motion has just ended.
2. The engine publishes the annotated frame and the motion reading.
3. A finished gesture goes into a queue that the Recognizer reads; the engine
   goes on to the next frame. A discard reason is dropped in the Practice Hall
   and counted in the Spell Chamber.
4. The Recognizer normalizes the gesture, predicts, and hands the prediction
   and the time it took to the Run Service, which passes it on by stage.
5. In the Practice Hall the Induction Service reports the confidence given to
   the chosen spell. In the Spell Chamber the Action Trigger compares the
   confidence with the threshold: at or above it the spell is recognized and
   its action is announced; below it the gesture is ignored and counted.

### 3.3 The Attunement

```text
 POSE        FIND                 TUNE                  DONE
 live view,  frosted still        mask over the still:  meter full
 countdown   picture; tap or      ball green, others    continue to the
 "pose"  --> drag over the    --> red; click to add --> Bonding
             tiles of the wand    or to drop
             (5 tiles)            (5 clicks)
```

1. **Pose.** The live view and a countdown of three seconds ask the wizard to
   hold the wand up where it can be seen. At zero the engine's latest frame
   freezes and stays the still picture for the rest of the Attunement.
2. **Find.** The page shows the still picture through frosted glass: tiles,
   each the average color of its pixels in the picture, in the places they
   have in the picture. A ball splits into tiles of its highlight, body and
   shadow. The wizard taps tiles, or drags across several, to say they show
   the wand.
   - The tiles are fine: 2% of the picture's height. There is no slider.
     Picks are kept as places in the picture, not as tiles.
   - A gentle **hint** lights tiles whose color is near the chosen wand's
     (the vision settings of the Wand Shop) so the wand is easier to see.
     Tiles are never hidden and the hint decides nothing.
   - The colors of the picked tiles, taken from all their usable pixels in
     the picture (not from the averaged tile), go to the library's color
     calibrator as samples. A tile with no usable color (gray, white, black)
     says so, adds nothing and does not count.
   - **Found** is the number of counted tiles over five, at most 1. The page
     shows it as a percentage and no count. When it reaches 1 the Attunement
     goes to Tune on its own. A drag that covers five tiles at once does so
     in one step.
3. **Tune.** The calibrator returns vision settings, the mask and the marked
   regions. The page draws the region that holds the picks in green and every
   other region in red, over the still picture, without the frost. The
   wizard clicks:
   - a click on the ball (green) adds a sample, which widens the ranges;
   - a click on a red region excludes its color: the calibrator narrows the
     ranges until that region is no longer marked, keeping every sample of
     the ball marked. If the two colors cannot be told apart, nothing
     changes and the guidance says the region shines just like the wand in
     this light, and suggests a new pose.
   The page sends such a click as `auto`: the server drops the region under
   it if it is marked as another thing, and otherwise adds to the wand.
   Every pick and click is kept, and the result is derived from all of them
   again, so it does not depend on their order. A "Pick more tiles" link goes
   back to Find, which keeps the picks.
   - **Alone** is the number of clicks over five, at most 1, but at most 0.8
     while another region is marked. When it reaches 1 (five clicks and no
     region marked) the Attunement is done. With no region marked from the
     start, the clicks confirm the ball.
4. **Meter.** The meter has two parts:

| Part | Share | Full when |
|---|---|---|
| Found | 50% | Five tiles with a usable color have been picked |
| Alone | 50% | Five clicks have been made and no other region is marked |

5. A new pose discards the picks and the clicks and returns to Pose.
6. When the meter is full, the settings are final for the induction and the
   wizard continues. Live detection is not tested here; the Bonding measures
   movement (`ID` 3.4).

### 3.4 The Bonding

```text
 STILL                       WAVE
 hold the wand still    -->  move the wand any way you like
 for 3 s -> idle speeds      for 5 s -> moving speeds
                 \             /
                  v           v
        library's motion calibrator --> motion settings
```

As in the data collection application, there are two measurements and no
orb or path. The page shows the live view, a progress ring, the instruction
and whether the wand is seen.

1. **Still.** The wizard is asked to hold the wand still where the camera
   sees it. The first half second is dropped (the wizard is getting ready),
   and the tip detections of the next three seconds are collected. The speeds
   of these give the idle measurement.
2. **Wave.** The wizard is asked to move the wand any way they like. After the
   same short wait, the tip detections of five seconds are collected. They
   give the moving measurement.
3. The two measurements go to the library's motion calibrator, which proposes
   the motion settings. If there are too few readings, or the movement is not
   clearly faster than the noise (too few strokes), the step reports why and
   can be repeated (the waving, not the stillness). The settings become the
   induction's motion settings, and the page shows them as two readings in
   the story's words: steadiness (from the idle speed) and swiftness (from the
   typical moving speed).
4. If the tip is not found for two seconds during a step, the step stops and
   says it cannot see the wand. Training again after it is done starts from
   the stillness.

## 4. Component Details

Each component is described by what it does, how it works, and what it
exchanges with the others.

### 4.1 Web UI

**What it does.** It is everything the user sees and touches. It holds no rules
of its own. It sends commands to the Application Server, shows what the
Application State says, draws the trail, the guide and the effects,
and plays the sounds.

**How it works.**

- It is a single-page application built the same way as the data collection
  Web UI: Preact and htm from vendored files as ES modules, no build step,
  80-column rule for JavaScript and CSS. Fonts are vendored too.
- **Data flow.** It keeps the latest state snapshot and renders from it. A
  user action is an HTTP request whose response says only whether it was
  accepted; the effect shows up in the next snapshot. The live video, the
  `motion` readings and the `action` events
  arrive as streams.
- **Theme.** A dark, candle-lit look.

| Element | Choice |
|---|---|
| Background | Midnight (`#0e0b1f`), panels in deep indigo (`#1b1535`) |
| Text | Parchment (`#f1e4c3`), muted text in mist (`#a59fc8`) |
| Accents | Gold (`#d4a94f`) for actions, ember (`#c26a3d`) for warnings |
| Display font | Cinzel, for titles and the navigation |
| Body font | EB Garamond, for text and numbers |
| Icons | Hand-drawn SVG: wand, star, scroll, key, hourglass, candle, owl, orb |
| Borders | Thin gold lines with corner flourishes; panels like scrolls |

  Both fonts are under the SIL Open Font License and are vendored with their
  versions and sources in `VERSIONS.md`. The icons are the application's own
  drawings, kept as SVG in the page, so nothing depends on an image file. The
  theme uses no logos or house crests (R7.4). Contrast between text and its
  background meets at least 4.5 to 1 (R7.5).
- **Navigation.** A path of six stars across the top, one for each stage, with
  the stage's name beneath: Gate, Wand Shop, Attunement, Training Ground,
  Practice Hall, Spell Chamber. The current star is large and gold; reached
  stages are lit and can be clicked; stages not yet reached are dim and
  locked.
- Pages:
  - **Gate**: the cameras, with a live view of the chosen one, the models
    (the mock marked as such; unusable ones greyed with the reason), the saved
    profiles ("returning wizards"), the warnings, and the button to begin.
  - **Wand Shop**: a shelf of the available wands, each a wand icon with a
    ball in its color, its name and description, and a mark when it has a
    saved calibration. Choosing one lights it and shows the four ways on
    (use it as it is, tune the color, tune the motion, tune both). A button
    opens the registration: color swatches, a name box with its suggestion
    and a button to suggest another.
  - **Attunement**: the live view or the frozen frame, the countdown, the
    frosted still picture with its hint, tapping and
    dragging over its tiles, the green and red regions over the still
    picture, sparks at clicks (gold for the ball, red for a region dropped),
    the meter with its two parts named in the story's words (Found, Alone),
    the guidance text and the Pose again button.
  - **Bonding**: the live view, a progress ring for the step (brighter while
    the wand is seen), the step's instruction, and, at the end, the two
    readings and the box to save a profile.
  - **Practice Hall**: the live view with the glowing trail, the list of
    spells (each with its sigil), the guide pattern of the chosen spell, the
    confidence of the last attempt at it, the strictness slider with the
    threshold it gives, and the buttons Keep practicing (no action) and Go to
    the Spell Chamber.
  - **Spell Chamber**: the live view with the effect layer over it; at the
    top of the view the latest spell (section below); the history of recent
    spells; the strictness slider; Pause or Resume; a muted line with the
    frame rate, the classification time and the number of ignored gestures.
- **The trail.** The page keeps the tip positions of the motion readings while
  the reading says moving, and draws them as a glowing line (a stroke). When
  the reading says idle, the stroke fades out over 1.5 seconds on its own and
  is dropped; moving again starts a new stroke, and a fading stroke is never
  brought back. The Spell Chamber draws the same trail under its effects when
  its checkbox "Show the path of the wand" is checked (on to begin with, kept
  in the browser).
- **Sigils.** The pattern of a spell, drawn as a glowing line inside a round
  medallion in the spell's color. The Spell Book provides the pattern points.
- **The latest spell.** A recognized result shows its sigil, the spell's name
  and the confidence as a percentage. The confidence also shapes the look.
  With *p* the confidence's place between the threshold and 1, from 0 to 1,
  the sigil's size is 0.8 plus 0.6 *p* of its full size, the glow opacity is
  0.3 plus 0.7 *p*, and the color moves from copper to bright gold. A
  confidence at the threshold is a small, dim sigil, and a confidence near 1 a
  large, bright one.
- **Effects.** A fixed set, drawn on a canvas over the live view for about
  two seconds. The action decides which and with what color and text.

| Effect | Look |
|---|---|
| `sparkle` | A burst of particles from the center, fading out |
| `flash` | A brief full-view wash of the color |
| `ripple` | Rings expanding from the center |
| `none` | Nothing visual |

- **Sounds.** Made in the browser with the Web Audio interface, from short
  synthesized presets, so the application needs no sound files.

| Preset | Sound | Used for |
|---|---|---|
| `chime` | Two rising bell notes | Spells, a successful step |
| `shimmer` | A high, airy sweep with soft notes | Spells |
| `whoosh` | A filtered noise sweep | Spells |
| `bell` | One low, long bell | Spells |
| `spark` | A very short high tick | A click in the Attunement |

  Browsers allow sound only after the user has interacted with the page, and
  pressing the Gate's button counts. A mute switch is in the navigation. If
  playback is refused, the page shows a notice with a button to enable sound.
- Keys: P pauses or resumes casting, M switches the live view to the detection
  mask. Esc returns to the previous stage.

**Interactions.** Sends HTTP requests to the Application Server. Receives
state snapshots, `motion` readings, `action` events and live video from it.

### 4.2 Application Server

**What it does.** It is the only door into the application. It serves the Web
UI, accepts requests, hands them to the right component, streams live video,
and sends the state, the motion readings and the action events to browsers.

**How it works.**

- It is a FastAPI application served by uvicorn, listening only on this
  computer (`127.0.0.1`, R8.8). The Web UI files are static files.
- Each endpoint (section 5.2) checks its input and calls one method of one
  component. It contains no recognition logic.
- The live video is a continuous multipart JPEG stream (MJPEG) of the engine's
  latest annotated frame, encoded only while a browser is connected.
- The event endpoint is a Server-Sent Events stream. A connecting browser
  first receives the current state snapshot, then a new snapshot at every
  change, the `motion` readings and the `action` events. Each browser has a
  bounded queue. A waiting snapshot is replaced by a newer one, old `motion`
  readings are dropped, and `action` events are never dropped while the
  browser is connected.
- Pictures (the frozen frame, the mask, sigils' data) are served as static
  responses.
- At startup it loads the configuration, and reports an invalid file by name
  and key (R8.7).

**Interactions.** Receives requests from the Web UI. Calls the Run Service,
the Induction Service, the Action Trigger and the Spell Book. Reads frames from
the Capture Engine and snapshots from the Application State.

### 4.3 Application State

**What it is.** The single record of what the running application is doing
now. It is not saved: at startup it holds only defaults.

**What it holds.** Every field has one owner, the only component that writes
it.

- **Journey**: the current stage and the stages reached, with the failure
  reason if beginning failed. Owner: Run Service.
- **Selection**: the chosen camera, model id, wand and profile name. Owner:
  Run Service for the camera, model and profile; Induction Service for the
  wand.
- **Model**: the loaded model's id, family, whether it is the mock, the label
  ids with display names and the test accuracy. Owner: Run Service.
- **Settings**: the vision and motion settings in force and where each came
  from (wand, calibration, profile or defaults). Owner: Induction Service.
- **Attunement**: the phase, the clicks made, the three parts of the meter,
  the guidance text and whether a mask is available. Owner: Induction
  Service.
- **Training**: the step, its progress, whether the tip is seen, the
  outcome of the last step and the two readings. Owner: Induction Service.
- **Practice**: the chosen spell and the last attempt (the confidence given
  to the chosen spell and the spell the classifier favored). Owner:
  Induction Service.
- **Warnings**: messages such as "camera mode differs from the request".
  Owner: Run Service.
- **Camera**: the device and the mode it delivers. Owner: Capture Engine.
- **Performance**: the measured frame rate. Owner: Capture Engine, updated
  about once a second.
- **Strictness** and **Threshold**: the strictness in force and the
  confidence threshold it gives. Owner: Action Trigger.
- **Latest result**, **History** and **Ignored count**: the recognized
  spells, newest first, up to the configured size, and the count of ignored
  gestures. Owner: Action Trigger.

The state is a snapshot of plain values. Updates are atomic and each one
produces a new snapshot for the event stream.

### 4.4 Run Service

**What it does.** It prepares the camera and the model, begins and ends the
journey, and routes predictions by stage.

**How it works.**

- **The camera.** The Capture Engine owns the camera from the Gate to the end
  of the application, as in the data collection application: one thread
  opens, reads and closes it. Choosing a camera at the Gate asks the Run
  Service to show it (`POST /api/camera/show`): the engine opens it, and the
  Gate shows its live view like any other page. Choosing the camera already
  open changes nothing. Beginning the journey uses the open camera (and opens
  another only if a different one was asked for); ending the journey, or
  going back to the Gate, leaves it open. Choosing a different camera while
  the journey is under way ends the journey and opens that camera. The
  camera is closed when the application stops.
- **Catalogs.** Cameras are listed with the library's camera listing, once,
  and again only on request, because listing opens every camera in turn.
  Models are the folders `models/<family>/<model id>/` that hold a
  `classifier.json`, plus the mock model; each is read with the library's
  description reader, and usability is decided by loading it, which checks the
  format and the normalization (R1.2). Profiles are the files of
  `config/profiles/`. Wands come from `config/wands.yaml`.
- **Begin.** In order: loads the actions (R8.7), the model, the spell patterns
  if the model is the mock, and the profile if one is chosen; checks that
  every label of the model has an action or warns; builds the Detector and
  Recognizer; asks the Capture Engine to open the camera and waits for its
  answer. Any failure sets the failure reason and releases what the journey
  opened; the camera stays open.
  Success enters the Wand Shop, or the Practice Hall for a profile.
- **Routing.** It receives each prediction and discard from the Recognizer and
  the Capture Engine and hands it to the Induction Service in the Practice
  Hall, to the Action Trigger in the Spell Chamber, and drops it otherwise.
- **End, pause, resume.** End closes the camera and discards the Detector and
  Recognizer. Pause and resume switch the engine between detect and track in
  the Spell Chamber.
- It refuses a request that does not fit the journey's state (a begin while
  one is under way, a change of camera or model after beginning, R1.6).
- It owns the Journey, the model and camera selection, Model and Warnings
  fields.

**Interactions.** Receives requests from the Application Server. Commands the
Capture Engine. Creates the Detector and Recognizer, and gives the Action
Trigger the actions and the labels of the model. Writes its fields to the
state.

### 4.5 Induction Service

**What it does.** It runs the Wand Shop, the Attunement, the Bonding
and the Practice Hall, and owns the settings they produce.

**How it works.**

- **Settings.** They start as the defaults of `config/vision.yaml` and
  `config/motion.yaml`. Choosing a wand replaces the vision settings it names
  (`config/wands.yaml`). The Attunement replaces the vision settings, the
  Training Ground the motion settings, and loading a profile replaces both. The
  Capture Engine reads the settings from the state and applies them when they
  change, so every click is visible at once.
- **Wand Shop.** Lists the wands and records the choice. Choosing again
  replaces the choice and the starting settings, and invalidates the later
  stages.
- **Attunement.** As section 3.3. It asks the engine for the latest raw frame
  to freeze, keeps it in memory, passes the clicks (to include or to exclude)
  to the library's color calibrator, writes the derived vision settings to the
  state and returns the mask with the green and red regions. Clicks arrive in
  view coordinates and are flipped to camera coordinates when the view is
  mirrored. It counts the picked tiles and the clicks for Found and Alone.
- **Bonding.** As section 3.4. It watches the engine's tip detections,
  collects those of the two steps and passes them to the library's motion
  calibrator.
- **Profiles.** It saves the vision and motion settings in force as a profile
  through the library, in the format data collection reads (R4.6), and loads
  a profile into the settings. It refuses a name that holds a path.
- **Practice Hall.** Chooses the spell to practice (or none). For each
  prediction the Run Service passes it, it records the confidence the
  classifier gave to the chosen spell, and the spell it favored, so the page
  can show how well the attempt went. No effect or sound is made. The trail
  and the guide are drawn by the Web UI (section 4.1).
- Each stage can be entered again, which starts it afresh. Going back never
  discards the settings of other stages.

**Interactions.** Receives requests from the Application Server and
predictions from the Run Service. Reads tip detections and frames from the
Capture Engine, patterns from the Spell Book, wands from the configuration.
Writes Selection (wand), Settings, Attunement, Training and Practice to the
state, and reads and writes `config/profiles/`.

### 4.6 Capture Engine

**What it does.** It owns the camera and the frame loop, and keeps the live
view.

**How it works.**

- One thread loops: grab a frame with a timestamp taken at grab time; run
  the Detector; draw the annotations (tip marker, motion state) or the
  detection mask; publish the picture as the latest frame, mirrored left to
  right when `mirrorPreview` is set; publish the `motion` reading, with the
  tip's position; hand a finished gesture
  to the Recognizer or a discard reason to the Run Service. Only the
  published picture is mirrored. Positions reach the Detector as the camera
  saw them (R6.9).
- The mode (track or detect, section 3.1) is set by the Run Service. In track
  mode the Detector's segmenter is off and the tip is still found.
- The engine reads the settings from the state and applies them between
  frames. It gives the Induction Service every tip detection as it is made,
  and the latest raw frame on request.
- It requests the configured mode, writes the mode the camera delivers to the
  state, and measures the frame rate from the frame timestamps.
- A camera that cannot open, or that returns no frame for two seconds, ends
  the journey with a reason (R8.6).

**Interactions.** Receives commands from the Run Service. Reads frames from
the library's frame source. Calls the Detector. Passes tip detections and
frames to the Induction Service, gestures to the Recognizer and discards to
the Run Service. Writes Camera and Performance to the state.

### 4.7 Detector and Recognizer

**Detector.** It chains the library's tracker and segmenter with the vision
and motion settings in force. One call takes a frame and returns the tip
detection, the motion reading (position, speed, moving or idle, thresholds),
and either nothing, a finished gesture (its timestamped positions) or a
discard reason. It does not open cameras, start threads or draw. The replay
command and the tests drive it with frames from a video file or positions
made by a test.

**Recognizer.** It holds the loaded classifier and runs on a worker thread
with a small queue (four gestures). For each gesture it normalizes with the
library's normalizer, predicts, measures the time the two steps took and hands
the prediction and the time to the Run Service. If the queue is full, the
gesture is dropped and counted as discarded with the reason `busy`; in
practice gestures are at least half a second apart, so this does not happen.
The replay command calls the same Recognizer step directly, without the
thread.

**Interactions.** The Detector is called by the Capture Engine or by replay.
The Recognizer receives gestures from them and sends predictions to the Run
Service.

### 4.8 Spell Book

**What it does.** It knows what each spell looks like, and stands in for a
trained model.

**How it works.**

- **Patterns.** One for each label: the path as the normalizer's steps (63
  steps of horizontal and vertical displacement, in frame-heights) and the
  typical duration. They are read from `config/spell-patterns.json`. The Spell
  Book gives the Web UI each pattern as points to draw, scaled to fit a
  square, and the display name and color from the labels and actions.
- **Building the patterns.** The command `wand-infer patterns build` reads the
  training data (`docs/architecture.md`, section 6) and, for each label,
  chooses the real gesture closest to the label's mean normalized gesture, so
  that each pattern is a gesture someone drew. It writes the file with the
  training data fingerprint and the normalization settings, so a stale file
  can be recognized. The file is committed, so the application itself needs
  neither the training data nor the packages that read it (N6).
- **Mock model.** A classifier of the library's interface whose labels are
  those of the patterns. For a normalized gesture it measures the distance
  from the gesture's steps to each pattern's steps, and turns the distances
  into probabilities that sum to 1, the nearest pattern getting the most. It
  is deliberately simple. A gesture equal to a pattern gets a confidence of at
  least 0.9 for that spell; random motion gets a low one. It is offered at the
  Gate as a mock, so that the whole journey, including the threshold and the
  confidence cue, can be tried before a trained model is available. Choosing
  a trained model instead changes nothing else in the application.

**Interactions.** Read by the Run Service (to build the mock model), the
Induction Service (the Practice Hall's spell list) and the Application Server.

### 4.9 Action Trigger

**What it does.** It turns predictions into recognized spells and their
actions.

**How it works.**

- **Strictness and threshold.** The strictness is between 0 (lenient) and 1
  (strict) and starts at the value in `config/actions.yaml`. The threshold is
  the lowest allowed threshold plus the strictness times the range between
  the lowest and the highest allowed (section 5.4). A change applies to the
  next gesture; past results are not reclassified (R6.6).
- **Result.** For a prediction at or above the threshold, a recognized
  result: an identifier (a counter), the time, the spell's label id and
  display name, the confidence, the classification time and the position of
  the confidence between the threshold and 1 (for the visual cue). A
  prediction below the threshold only increments the ignored count (R6.4). A
  discard is not a result.
- **Action.** For a recognized result, the entry of the spell in
  `config/actions.yaml`, or the default entry when there is none. An action
  holds the effect, its color, the text (the spell's display name unless the
  entry sets one) and the sound preset.
- **Event.** For each recognized result it adds the result to the history and
  sends an `action` event with the result identifier, the spell, the
  confidence and position, the effect, color, text and sound.
- **Preview.** A request to preview a spell sends an `action` event of kind
  `preview` with that spell's action and a confidence of 1. Previews are not
  added to the history.
- It owns the Strictness, Threshold, Latest result, History and Ignored count
  fields.

**Interactions.** Receives predictions from the Run Service. Receives
strictness changes and preview requests from the Application Server. Writes
its fields to the state and sends events to the Application Server.

## 5. Interfaces

### 5.1 Event stream

| Event | Carries |
|---|---|
| `state` | The whole Application State snapshot, on connect and on change |
| `motion` | Tip position, speed, moving or idle, thresholds (a stream) |
| `action` | Result id, kind, spell, confidence, effect, color, text, sound |

### 5.2 HTTP interface

| Endpoint | Purpose |
|---|---|
| `GET /api/stream` | Live video; `view=camera` or `view=mask` |
| `GET /api/events` | The event stream |
| `GET /api/state` | The current snapshot |
| `GET /api/cameras` | List cameras; `?refresh=true` looks again |
| `GET /api/models` | List models, with usability and reason |
| `GET /api/profiles` | List profiles |
| `GET /api/wands` | List wands |
| `GET /api/spells` | The spells of the model: name, color, pattern points |
| `POST /api/journey/begin` | Begin with a camera, a model and maybe a profile |
| `POST /api/journey/stage` | Go to a stage already reached |
| `POST /api/journey/advance` | Finish the current stage and go to the next |
| `POST /api/journey/end` | End the journey and close the camera |
| `PUT /api/wand` | Choose a wand (loads its saved calibration if it has one) |
| `POST /api/wands` | Register a wand: a color and a name |
| `GET /api/wands/suggestion` | A suggested name for a color (`?color=`) |
| `POST /api/journey/route` | After choosing: use it, or tune what is needed |
| `PUT /api/wand/settings` | Keep the settings in force for the chosen wand |
| `POST /api/attunement/pose` | Start (or restart) the pose countdown |
| `POST /api/attunement/clicks` | A click: include, exclude or auto |
| `GET /api/attunement/frame` | The still picture |
| `GET /api/attunement/hints` | Tiles near the wand's color, for `?tile=` |
| `POST /api/attunement/picks` | Tiles tapped or dragged over, as patches |
| `GET /api/attunement/mask` | The mask over the frozen frame |
| `POST /api/training/start` | Start or repeat the current step |
| `PUT /api/profiles/{name}` | Save the settings in force as a profile |
| `PUT /api/practice/spell` | Choose the spell to practice, or none |
| `PUT /api/strictness` | Change the strictness |
| `POST /api/run/pause` | Pause casting |
| `POST /api/run/resume` | Resume casting |
| `POST /api/actions/{label}/preview` | Send the action of a spell |
| `POST /api/camera/show` | Open a camera at the Gate and keep it open |

Responses to commands report only success or an error with its reason; the
result appears in the next `state` event.

### 5.3 Command line

| Command | Purpose |
|---|---|
| `wand-infer serve` | Start the application |
| `wand-infer models` | List the models and whether each is usable |
| `wand-infer replay <video>` | Run the pipeline on a video file |
| `wand-infer patterns build` | Build the spell patterns from training data |

`serve` takes `--config <folder>`, `--model <id>`, `--profile <name>`,
`--camera <index>` and `--port <number>`, which override the configuration.
`replay` takes `--model` and `--profile` (required), `--strictness` and
`--json`. It prints one line for each result: the time in the video, the kind
(recognized, ignored or discarded), the spell and the confidence (or the
discard reason); with `--json`, one JSON object per line. It uses the Detector,
the Recognizer and the Action Trigger's threshold rule, without a camera or a
browser. `patterns build` takes `--training-data <folder>`.

### 5.4 Configuration

`config/inference.yaml`, with camel case keys. `inference.local.yaml`
overrides it per machine and is not in git.

| Key | Meaning | Default |
|---|---|---|
| `modelsLocation` | Folder that holds the models | `models` |
| `model` | Model id to preselect (`mock` for the mock model) | `mock` |
| `profile` | Profile to preselect | none |
| `server.host`, `server.port` | Where the app listens | local only, 8001 |
| `camera.index` | Preferred camera | 0 |
| `camera.width`, `.height`, `.fps` | Requested mode | 640, 480, 30 |
| `mirrorPreview` | Show the live view mirrored | true |
| `historySize` | Recognized spells kept in the history | 10 |

`config/wands.yaml`: the wands of the Wand Shop. Each has an `id`, a `name`, a
`description`, the `color` of the ball for display (a hex color) and `vision`,
the vision settings that differ from `vision.yaml` for this color (keys as in
`lib/docs/design.md`, section 6). It ships with a wand for each ball color the
project has: orange (the defaults of `vision.yaml`) and yellow (taken from the
yellow profile). Wands the wizard registers are in `config/wands.local.yaml`
(same format, not in git), which is read after `wands.yaml`.

`config/actions.yaml`:

```yaml
strictness: 0.5
thresholdRange:
  min: 0.40
  max: 0.95
default:
  effect: sparkle
  color: "#ffd166"
  sound: chime
spells:
  alohomora:
    effect: ripple
    color: "#f2c14e"
    sound: chime
```

An entry has `effect` (one of section 4.1), `color` (a hex color), `text`
(optional) and `sound` (a preset of section 4.1, or null). The strictness is
between 0 and 1 and `thresholdRange` has `min` below `max`, both between 0 and
1. The file ships with an entry for every label of `labels.yaml`:

| Spell | Effect | Color | Sound |
|---|---|---|---|
| `alohomora` | `ripple` | `#f2c14e` | `chime` |
| `reparo` | `sparkle` | `#7bdff2` | `shimmer` |
| `silencio` | `flash` | `#b8c0ff` | `bell` |
| `revelio` | `ripple` | `#fff3b0` | `shimmer` |
| `aparecum` | `sparkle` | `#ff9770` | `whoosh` |
| `herbivicus` | `sparkle` | `#80ed99` | `chime` |
| `expelliarmus` | `flash` | `#ef476f` | `whoosh` |

`config/spell-patterns.json`: written by `patterns build`, with
`formatVersion`, the training data `fingerprint`, the `normalization` settings
and, for each label id, its `steps` (a list of horizontal and vertical
displacements) and `durationS`.

## 6. Data

The application reads and writes no recorded data (N7). It reads:

- `models/<family>/<model id>/`: the classifier files
  (`lib/docs/design.md`, section 13).
- `config/vision.yaml`, `config/motion.yaml` and `config/profiles/`: the
  settings (`docs/architecture.md`, section 5.3).
- `config/labels.yaml`: the display names of the labels.
- `config/wands.yaml`, `config/actions.yaml`, `config/spell-patterns.json` and
  `config/inference.yaml`: the wands, the actions, the patterns and the
  application settings.

It writes one kind of file: a profile in `config/profiles/`, when the wizard
saves one. A label id of the model with no entry in `labels.yaml` is shown by
its id.

## 7. Testing

- **Configuration**: valid files load; each invalid kind (missing key, unknown
  effect or sound, bad color, strictness or range out of order or bounds)
  gives a message that names the file and key; the local override replaces
  values; the shipped files load and cover every label.
- **Catalogs**: a folder of synthetic classifiers gives the expected list,
  with an unknown format and a mismatched normalization marked unusable with
  their reasons, and the mock always present; profiles and wands list from a
  temporary config folder.
- **Detector**: synthetic frames of a moving colored disc, or positions from a
  test, give a gesture, each discard reason and the motion readings; the
  segmenter being off gives the tip but no gesture.
- **Recognizer**: a fake classifier gives known predictions; a gesture gets
  normalized and classified once, in order; a full queue gives `busy`.
- **Spell Book**: patterns build from a small synthetic training data file and
  come out as real gestures of it; the mock gives its own spell at least 0.9
  for each pattern, and a batch equals single predictions; a pattern file of
  another normalization version is refused.
- **Action Trigger**: predictions on both sides of the threshold give
  recognized and ignored; the strictness maps to the threshold across the
  range; a spell with no entry gets the default; the history keeps only
  `historySize` results; a preview sends an event and no history entry.
- **Attunement**: synthetic frames of a disc with a color near and far from
  the wand's give a meter that fills with clicks on the disc, stays low with
  clicks elsewhere, reports another matching region, and needs the live check;
  a new pose resets it.
- **Bonding**: synthetic tip positions that rest and then move in any
  pattern give completion; resting through the second step gives the repeat
  message; the motion settings equal the library's calibrator's on the same
  detections.
- **Profiles**: a saved profile loads back to the same settings and is read
  by data collection's loader; a name with a path is refused.
- **Engine and journey**: a fake frame source drives begin, each stage, going
  back, pause, resume, end and the failure paths (camera that cannot open,
  frames that stop); the published picture is mirrored and the positions are
  not.
- **Server**: with the test client, each endpoint, the event stream (snapshot
  first, then changes, actions never dropped) and the video stream.
- **Replay**: a synthetic video with known gestures and a fake classifier
  prints the expected results.
- **Real model**: a saved model from the training tool loads and predicts in an
  environment without the training package (N6).
- A camera and a person are not needed by any automated test. The real-camera
  checks are a manual list (tasks INF-V2 and INF-V3).

## 8. Requirement coverage

| Requirement | Design |
|---|---|
| R1 | 3.1, 4.1, 4.4 |
| R2 | 4.1, 4.5, 5.4 |
| R3 | 3.3, 4.1, 4.5 |
| R4 | 3.4, 4.1, 4.5 |
| R5 | 4.1, 4.5, 4.8 |
| R6 | 3.2, 4.1, 4.6, 4.7, 4.9 |
| R7 | 4.1 |
| R8 | 4.2, 4.4, 4.6, 5.3, 5.4 |
| N1 | 2.2, 4.7 |
| N2 | 3.2, 4.7 |
| N3 | 4.6, 4.7 |
| N4 | 7 |
| N5 | 4.7, 7 |
| N6 | 4.8, 7 |
| N7 | 6 |

## 9. Later iteration and To Do

**Later iteration: the spell challenge** (`requirements.md`, section 5). The
Spell Chamber would gain a game mode: the application names a spell and starts
a timer; the wizard casts it; a recognized result of that spell scores points
that grow with the confidence and with the time left, and a timeout loses
points. The Action Trigger already produces a result with the spell and the
confidence for every recognized gesture, and the strictness already sets how
confident a cast must be, so the game needs a new component that chooses
spells, runs the timer and keeps the score, and a new page. Nothing in the
induction changes.

Items to fill in before this document is approved:

- Effects and sounds: the mechanism and the first choices are fixed (section
  4.1 and 5.4); the final colors, effects and sounds are chosen when the
  application has run with real people.
- The threshold range and the default strictness, once a real model has a
  training report (`training/docs/design.md`, section 9.3).
- Wands for the other ball colors the project has, once those balls are
  photographed under the camera.
- Final values for the motion settings (`docs/architecture.md`, section 7).
