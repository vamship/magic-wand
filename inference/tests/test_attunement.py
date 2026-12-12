import numpy as np
import pytest
from support import shaded_ball_frame, tiles_over

from wand_core.settings import VisionSettings
from wand_core.types import TipDetection
from wand_infer.induction.attunement import (
    COUNTDOWN_S,
    Attunement,
    AttunementError,
)
from wand_infer.state import ApplicationState, AttunementPhase

NEAR = ((21, 200, 200), (0.2, 0.25), 0.07)  # hue just inside the range
SAME = ((15, 200, 200), (0.2, 0.25), 0.07)
OTHER_AT = (0.2, 0.25)
BACKGROUND = [(0.05, 0.8, 0.12, 0.9)]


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
        assert self.view.phase is AttunementPhase.FIND

    def verify(self, seconds=2.5, miss_every=0, start=0.0):
        t, index = start, 0
        while t <= start + seconds:
            found = not miss_every or index % miss_every != 0
            detection = (
                TipDetection(t, True, 0.5, 0.5, 0.04)
                if found
                else TipDetection(t, False)
            )
            self.attunement.on_frame(detection)
            t += 1 / 30
            index += 1


@pytest.fixture
def setup():
    return Setup(shaded_ball_frame())


def test_pose_counts_down_and_then_freezes_the_frame(setup):
    setup.attunement.pose()
    view = setup.view
    assert view.phase is AttunementPhase.POSE
    assert view.countdown_ends_at == pytest.approx(setup.now + COUNTDOWN_S)
    setup.now += 1.0
    setup.attunement.on_frame(TipDetection(0.0, False))
    assert setup.view.phase is AttunementPhase.POSE
    assert setup.attunement.frozen_image() is None
    setup.now += COUNTDOWN_S
    setup.attunement.on_frame(TipDetection(0.1, False))
    assert setup.view.phase is AttunementPhase.FIND
    assert setup.attunement.frozen_image().shape == (480, 640, 3)


def test_picking_tiles_over_the_ball_finds_it_and_goes_to_verify(setup):
    setup.freeze()
    setup.attunement.pick(tiles_over())
    view = setup.view
    assert view.picks == 3
    assert view.found_part == 1.0 and view.alone_part == 1.0
    assert view.steady_part == 0.0
    assert view.meter == pytest.approx(0.7)
    assert view.phase is AttunementPhase.VERIFY and view.other_regions == 0
    assert setup.applied[-1].hue_center == 15


def test_tiles_of_the_background_find_nothing_and_say_why(setup):
    setup.freeze()
    setup.attunement.pick(BACKGROUND)
    view = setup.view
    assert view.phase is AttunementPhase.FIND and view.picks == 0
    assert view.meter == 0.0 and "no color" in view.guidance
    assert setup.applied[-1] == VisionSettings()  # the starting settings


def test_a_click_finds_the_ball_too(setup):
    setup.freeze()
    setup.attunement.click(0.5, 0.5)
    assert setup.view.found_part == 1.0 and setup.view.picks == 1


def test_there_is_no_limit_on_picks_and_clicks():
    setup = Setup(shaded_ball_frame(extras=[NEAR]))
    setup.freeze()
    for _ in range(4):
        setup.attunement.pick(tiles_over())
    for _ in range(6):
        setup.attunement.click(0.5, 0.5)
    assert setup.view.phase is AttunementPhase.TUNE
    assert setup.view.picks == 18  # tiles and clicks
    assert setup.view.meter == pytest.approx(0.3)  # not tied to the count


def test_a_steady_detection_completes_the_attunement(setup):
    setup.freeze()
    setup.attunement.pick(tiles_over())
    setup.verify(seconds=1.0)
    assert 0.3 < setup.view.steady_part < 0.7
    assert setup.view.phase is AttunementPhase.VERIFY
    setup.verify(seconds=2.5, start=1.1)
    view = setup.view
    assert view.phase is AttunementPhase.DONE
    assert view.meter == 1.0 and view.steady_part == 1.0
    assert setup.attunement.done


def test_the_steady_part_reaches_full_with_uneven_frame_times(setup):
    setup.freeze()
    setup.attunement.pick(tiles_over())
    t, rng = 0.0, np.random.default_rng(1)
    while setup.view.phase is AttunementPhase.VERIFY and t < 6.0:
        setup.attunement.on_frame(TipDetection(t, True, 0.5, 0.5, 0.04))
        t += 0.031 + rng.uniform(0, 0.006)
    assert setup.view.phase is AttunementPhase.DONE
    assert setup.view.steady_part == 1.0


def test_a_lapse_of_detection_resets_the_steady_part(setup):
    setup.freeze()
    setup.attunement.pick(tiles_over())
    setup.verify(seconds=1.2)
    assert setup.view.steady_part > 0.4
    t = 1.3
    for _ in range(25):
        setup.attunement.on_frame(TipDetection(t, False))
        t += 1 / 30
    assert setup.view.steady_part == 0.0
    assert "lost" in setup.view.guidance
    assert setup.view.phase is AttunementPhase.VERIFY


def test_occasional_missed_frames_are_tolerated(setup):
    setup.freeze()
    setup.attunement.pick(tiles_over())
    setup.verify(seconds=3.0, miss_every=20)
    assert setup.view.phase is AttunementPhase.DONE


def test_another_region_keeps_alone_empty_until_it_is_dropped():
    setup = Setup(shaded_ball_frame(extras=[NEAR]))
    setup.freeze()
    setup.attunement.pick(tiles_over())
    view = setup.view
    assert view.phase is AttunementPhase.TUNE and view.other_regions == 1
    assert view.found_part == 1.0 and view.alone_part == 0.0
    assert view.meter == pytest.approx(0.3)
    assert "Something else" in view.guidance
    before = setup.applied[-1]
    setup.attunement.exclude(*OTHER_AT)
    view = setup.view
    assert view.other_regions == 0 and view.alone_part == 1.0
    assert view.phase is AttunementPhase.VERIFY
    assert setup.applied[-1].hue_half_width < before.hue_half_width


def test_a_region_of_the_same_color_cannot_be_dropped():
    setup = Setup(shaded_ball_frame(extras=[SAME]))
    setup.freeze()
    setup.attunement.pick(tiles_over())
    before = setup.applied[-1]
    setup.attunement.exclude(*OTHER_AT)
    view = setup.view
    assert view.phase is AttunementPhase.TUNE and view.alone_part == 0.0
    assert "Pose again" in view.guidance
    assert setup.applied[-1] == before


def test_the_overlay_marks_the_wand_green_and_the_others_red():
    setup = Setup(shaded_ball_frame(extras=[NEAR]))
    setup.freeze()
    setup.attunement.pick(tiles_over())
    shown = setup.attunement.mask_overlay()
    plain = setup.attunement.frozen_image()
    assert shown.shape == plain.shape
    ball = shown[240, 320].astype(int)
    other = shown[int(0.25 * 480), int(0.2 * 640)].astype(int)
    assert ball[1] > ball[2] and ball[1] > ball[0]  # green
    assert other[2] > other[1] and other[2] > other[0]  # red


def test_requests_out_of_phase_are_refused(setup):
    with pytest.raises(AttunementError):
        setup.attunement.pick(tiles_over())
    setup.freeze()
    with pytest.raises(AttunementError, match="find the wand"):
        setup.attunement.exclude(0.2, 0.25)
    with pytest.raises(ValueError):
        setup.attunement.click(1.5, 0.5)
    with pytest.raises(ValueError):
        setup.attunement.pick([(0.5, 0.5, 1.5, 0.6)])
    setup.attunement.pick(tiles_over())  # now in Verify
    with pytest.raises(AttunementError):
        setup.attunement.click(0.5, 0.5)


def test_a_new_pose_discards_everything(setup):
    setup.freeze()
    setup.attunement.pick(tiles_over())
    setup.attunement.pose()
    view = setup.view
    assert view.phase is AttunementPhase.POSE
    assert view.picks == 0 and view.meter == 0.0
    assert setup.attunement.frozen_image() is None
    assert setup.applied[-1] == VisionSettings()


def test_picks_and_the_picture_are_mirrored_when_the_view_is():
    frame = shaded_ball_frame((0.8, 0.5))
    mirrored = Setup(frame, mirror=True)
    mirrored.freeze()
    mirrored.attunement.pick(tiles_over((0.2, 0.5)))  # as the wizard sees it
    assert mirrored.view.found_part == 1.0
    assert mirrored.view.phase is AttunementPhase.VERIFY
    plain = Setup(frame, mirror=False)
    plain.freeze()
    plain.attunement.pick(tiles_over((0.2, 0.5)))
    assert plain.view.found_part == 0.0  # the background there
    shown = mirrored.attunement.frozen_image()
    assert np.array_equal(shown, frame[:, ::-1])


def test_hints_light_tiles_near_the_wand_color(setup):
    setup.freeze()
    hints = setup.attunement.hints(0.04)
    assert hints["rows"] == 25 and hints["columns"] == 34
    tiles = np.array(hints["tiles"])
    assert len(tiles) > 5
    x = (tiles[:, 0] + 0.5) / hints["columns"]
    y = (tiles[:, 1] + 0.5) / hints["rows"]
    assert np.all(np.hypot((x - 0.5) * 1.33, y - 0.5) < 0.2)  # on the ball
    coarse = setup.attunement.hints(0.1)
    assert coarse["rows"] == 10 and 0 < len(coarse["tiles"]) < len(tiles)
    with pytest.raises(ValueError):
        setup.attunement.hints(0.5)


def test_hints_need_a_frozen_picture():
    setup = Setup(shaded_ball_frame())
    with pytest.raises(AttunementError):
        setup.attunement.hints(0.04)


def test_an_automatic_click_excludes_a_red_region_and_includes_otherwise():
    setup = Setup(shaded_ball_frame(extras=[NEAR]))
    setup.freeze()
    setup.attunement.pick(tiles_over())
    assert setup.view.other_regions == 1
    assert setup.attunement.click_auto(0.5, 0.5) == "include"  # the ball
    assert setup.attunement.click_auto(0.9, 0.9) == "include"  # nothing there
    assert setup.attunement.click_auto(*OTHER_AT) == "exclude"
    assert setup.view.other_regions == 0
    assert setup.view.phase is AttunementPhase.VERIFY
