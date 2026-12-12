import cv2
import numpy as np
import pytest

from wand_core.calibration.color import ColorCalibrator
from wand_core.settings import VisionSettings
from wand_core.testing.synthetic import SceneStyle, render_frame
from wand_core.types import TipDetection
from wand_infer.induction.attunement import (
    CLICKS_NEEDED,
    COUNTDOWN_S,
    Attunement,
    AttunementError,
)
from wand_infer.state import ApplicationState, AttunementPhase

DISC = (0.5, 0.5)
OFFSETS = [(0, 0), (0.01, 0), (-0.01, 0), (0, 0.012), (0, -0.012)]
CLICKS = [(DISC[0] + dx, DISC[1] + dy) for dx, dy in OFFSETS]


class Setup:
    def __init__(self, frame, mirror=False, base=None):
        self.state = ApplicationState()
        self.now = 1000.0
        self.frame = frame
        self.applied = []
        self.attunement = Attunement(
            self.state,
            base or VisionSettings(),
            lambda: (self.frame, 0.0),
            self.applied.append,
            mirror=mirror,
            clock=lambda: self.now,
        )

    @property
    def view(self):
        return self.state.snapshot.attunement

    def freeze(self):
        self.attunement.pose()
        self.now += COUNTDOWN_S + 0.1
        self.attunement.on_frame(TipDetection(0.0, False))
        assert self.view.phase is AttunementPhase.CLICKING

    def verify(self, seconds=2.5, miss_every=0, start=0.0):
        t, index = start, 0
        while t <= start + seconds:
            found = not miss_every or index % miss_every != 0
            self.attunement.on_frame(
                TipDetection(t, found, 0.5, 0.5, 0.04)
                if found
                else TipDetection(t, False)
            )
            t += 1 / 30
            index += 1


def frame_with_disc(center=DISC, style=None):
    return render_frame(style or SceneStyle(), center)


@pytest.fixture
def setup():
    return Setup(frame_with_disc())


def test_pose_counts_down_and_then_freezes_the_frame(setup):
    setup.attunement.pose()
    view = setup.view
    assert view.phase is AttunementPhase.POSE
    assert view.countdown_ends_at == pytest.approx(setup.now + COUNTDOWN_S)
    setup.now += 1.0
    setup.attunement.on_frame(TipDetection(0.0, False))
    assert setup.view.phase is AttunementPhase.POSE  # not yet
    assert setup.attunement.frozen_image() is None
    setup.now += COUNTDOWN_S
    setup.attunement.on_frame(TipDetection(0.1, False))
    assert setup.view.phase is AttunementPhase.CLICKING
    assert setup.attunement.frozen_image().shape == (480, 640, 3)


def test_clicks_on_the_disc_fill_the_meter_and_enter_verify(setup):
    setup.freeze()
    meters = []
    for point in CLICKS:
        setup.attunement.click(*point)
        meters.append(setup.view.meter)
    view = setup.view
    assert view.clicks == CLICKS_NEEDED
    assert view.clicks_part == 1.0 and view.clean_part == 1.0
    assert view.steady_part == 0.0
    assert view.meter == pytest.approx(0.7)
    assert meters == sorted(meters) and meters[0] < meters[-1]
    assert view.phase is AttunementPhase.VERIFY
    assert view.other_regions == 0


def test_the_derived_settings_equal_the_calibrators(setup):
    setup.freeze()
    expected = ColorCalibrator(VisionSettings())
    for point in CLICKS:
        setup.attunement.click(*point)
        result = expected.add_clicks(setup.frame, [point])
    assert setup.applied[-1] == result.settings


def test_a_steady_detection_completes_the_attunement(setup):
    setup.freeze()
    for point in CLICKS:
        setup.attunement.click(*point)
    setup.verify(seconds=1.0)
    assert 0.3 < setup.view.steady_part < 0.7
    assert setup.view.phase is AttunementPhase.VERIFY
    setup.verify(seconds=2.5, start=1.1)
    view = setup.view
    assert view.phase is AttunementPhase.DONE
    assert view.meter == 1.0 and view.steady_part == 1.0
    assert setup.attunement.done


def test_a_lapse_of_detection_resets_the_steady_part(setup):
    setup.freeze()
    for point in CLICKS:
        setup.attunement.click(*point)
    setup.verify(seconds=1.2)
    assert setup.view.steady_part > 0.4
    t = 1.3
    for _ in range(25):  # the wand is gone for most of a second
        setup.attunement.on_frame(TipDetection(t, False))
        t += 1 / 30
    assert setup.view.steady_part == 0.0
    assert "lost" in setup.view.guidance
    assert setup.view.phase is AttunementPhase.VERIFY


def test_occasional_missed_frames_are_tolerated(setup):
    setup.freeze()
    for point in CLICKS:
        setup.attunement.click(*point)
    setup.verify(seconds=3.0, miss_every=20)  # one miss in twenty
    assert setup.view.phase is AttunementPhase.DONE


def two_disc_frame():
    frame = frame_with_disc()
    cv2.circle(frame, (100, 100), 20, (0, 150, 240), -1)  # same color
    return frame


def test_another_disc_of_the_same_color_keeps_clean_empty():
    setup = Setup(two_disc_frame())
    setup.freeze()
    for point in CLICKS:
        setup.attunement.click(*point)
    view = setup.view
    assert view.other_regions >= 1
    assert view.clean_part == 0.0
    assert view.clicks_part == 1.0
    assert view.phase is AttunementPhase.CLICKING  # no verify
    assert "Something else" in view.guidance
    assert view.meter < 0.5


def test_clicks_on_the_background_do_not_count(setup):
    setup.freeze()
    setup.attunement.click(0.1, 0.9)
    view = setup.view
    assert view.clicks == 0 and view.meter == 0.0 and view.clean_part == 0.0
    assert "no color" in view.guidance


def test_a_new_pose_discards_the_clicks_and_the_mask(setup):
    setup.freeze()
    for point in CLICKS[:3]:
        setup.attunement.click(*point)
    assert setup.attunement.mask_overlay() is not None
    setup.attunement.pose()
    view = setup.view
    assert view.phase is AttunementPhase.POSE
    assert view.clicks == 0 and view.meter == 0.0
    assert setup.attunement.frozen_image() is None
    assert setup.applied[-1] == VisionSettings()  # the starting settings


def test_a_click_is_flipped_when_the_view_is_mirrored():
    frame = frame_with_disc((0.8, 0.5))
    mirrored = Setup(frame, mirror=True)
    mirrored.freeze()
    mirrored.attunement.click(0.2, 0.5)  # the disc as the wizard sees it
    assert mirrored.view.clicks == 1 and mirrored.view.clean_part == 1.0
    plain = Setup(frame, mirror=False)
    plain.freeze()
    plain.attunement.click(0.2, 0.5)
    assert plain.view.clicks == 0
    # The pictures are mirrored for the wizard.
    shown = mirrored.attunement.frozen_image()
    assert np.array_equal(shown, frame[:, ::-1])


def test_the_overlay_tints_the_wand(setup):
    setup.freeze()
    setup.attunement.click(*CLICKS[0])
    plain = setup.attunement.frozen_image()
    overlay = setup.attunement.mask_overlay()
    assert overlay.shape == plain.shape
    assert not np.array_equal(overlay, plain)


def test_requests_out_of_phase_are_refused(setup):
    with pytest.raises(AttunementError, match="pose first"):
        setup.attunement.click(0.5, 0.5)
    setup.freeze()
    with pytest.raises(ValueError):
        setup.attunement.click(1.5, 0.5)


def test_the_steady_part_reaches_full_with_uneven_frame_times(setup):
    setup.freeze()
    for point in CLICKS:
        setup.attunement.click(*point)
    t = 0.0
    rng = np.random.default_rng(1)
    while setup.view.phase is AttunementPhase.VERIFY and t < 6.0:
        setup.attunement.on_frame(TipDetection(t, True, 0.5, 0.5, 0.04))
        t += 0.031 + rng.uniform(0, 0.006)  # never exactly on the window
    assert setup.view.phase is AttunementPhase.DONE
    assert setup.view.steady_part == 1.0
