# Magic Wand on mrunalnshah.github.io and LinkedIn

> **Version** 2 | **Updated** 2026-12-27 | **Final**

## Overview

This folder holds a ready-made Magic Wand page for the personal website
(`github.com/mrunalnshah/mrunalnshah.github.io`), in the site's own format,
and the text for LinkedIn. Copy the files into the website as the steps say;
nothing here is published by itself.

## Contents

| Path | Goes to, in the website |
|---|---|
| `assets/cv/magic-wand/` | `assets/cv/magic-wand/` (the images, about 1.3 MB) |
| `data/pages/magic-wand.json` | `data/pages/magic-wand.json` (the story page) |
| `cv-entry.json` | pasted into `data/cv.json`, the `projects` section |
| `home.json` | the whole `data/home.json`, with the Magic Wand lines |
| `make_assets.py` | stays here: rebuilds `assets/` from this repository |

## Update the website, step by step

1. **Get the site.** In a terminal:

   ```text
   git clone https://github.com/mrunalnshah/mrunalnshah.github.io.git
   cd mrunalnshah.github.io
   git checkout -b magic-wand
   ```

2. **Copy the images and the story page** (`MW` is this repository):

   ```text
   MW=~/Workaholic/magic-wand/submissions/website
   cp -R "$MW/assets/cv/magic-wand" assets/cv/
   cp "$MW/data/pages/magic-wand.json" data/pages/
   ```

3. **Add the list entry.** Open `data/cv.json`, find the section with
   `"id": "projects"`, and paste the whole of `cv-entry.json` between the
   brackets of its `"entries": [ ]`. It is the first project, so no comma is
   needed; later projects go above it, followed by a comma.

4. **Add it to the home page.** Replace `data/home.json` with `home.json`
   from this folder: it is the site's home page with Magic Wand added at the
   top of `shipped` and `log`, as `last shipped`, and `updated` set to
   `Dec 2026`.

5. **Look at it.** Run `python3 -m http.server`, open
   <http://localhost:8000/projects.html>, then click the Magic Wand card. If a
   JSON file has a mistake, the page names the file at the top.

6. **Publish.**

   ```text
   git add assets/cv/magic-wand data/pages/magic-wand.json \
     data/cv.json data/home.json
   git commit -m "Add the Magic Wand project"
   git push -u origin magic-wand
   ```

   Then merge the branch into `main` on GitHub (or push straight to `main`).
   GitHub Pages publishes in a minute or two, at
   `https://mrunalnshah.github.io/entry.html?section=projects&id=magic-wand`.

Before publishing:

- Read the `quote` in `cv-entry.json`: it is a draft in your voice; change it
  to your own words.
- In Google Drive, share the video as **Anyone with the link**, or the
  `[video]` link asks visitors to sign in.
- `links.report` is `""`, so it is hidden. Put the report's PDF in
  `assets/cv/magic-wand/report.pdf` and set it to that path to show
  `[report]`.

## LinkedIn

**Projects section** (Profile → Add profile section → Projects):

- **Name:** Magic Wand: recognizing spells from wand motion with a webcam
- **Dates:** Nov 2026 to Dec 2026
- **Associated with:** Northeastern University
- **Contributors:** Vamshi, Yuqi, Xiaowen
- **Link and media:** the website page; the GitHub repository; the video
- **Skills:** Machine Learning, PyTorch, scikit-learn, OpenCV, Python
- **Description:**

  > A webcam and a ping-pong ball on a stick become a magic wand: draw one of
  > 7 spells in the air, and the system names it, or ignores motions that
  > aren't spells.
  >
  > We recorded our own data, 7,101 gestures from four people, turned every
  > gesture into 190 numbers (direction and speed over time), and compared
  > four model families with 5-fold cross-validation and a held-out test set.
  > I built the SVM, logistic regression, and random forest models, ran the
  > comparison, and wrote the report.
  >
  > All four models name spells with 99.4% to 99.8% accuracy. The real test
  > was rejecting fakes, spells drawn backward: only the random forest
  > separated them (rejection AUC 0.99).

**Post** (attach the video, or the `pipeline.gif` and `thumb.gif` images;
LinkedIn shows a GIF as a still, so the video works best):

> Can a webcam and a ping-pong ball on a stick cast a spell? 🪄
>
> For our Machine Learning course (EECE5644) at Northeastern, four of us
> built a magic wand: draw one of 7 Harry Potter spells in the air, and the
> computer names it.
>
> What I learned:
> → Naming the spell was the easy part. With the right features (64 points
>   in time, each step's direction and speed), every model scored above 99.4%
>   on gestures it had never seen.
> → Knowing when it's NOT a spell is the hard part. We tested every model on
>   spells drawn backward. Most were still confident; only the random forest
>   rejected them (AUC 0.99).
> → No dataset existed, so we recorded our own: 7,101 gestures.
>
> I built three of the four model families and the comparison. Thank you,
> Vamshi, Yuqi, and Xiaowen.
>
> Full write-up with animations: https://mrunalnshah.github.io/entry.html?section=projects&id=magic-wand
>
> #MachineLearning #ComputerVision #Northeastern

Tag your teammates by typing `@` and their names in the post.
