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
SAME = ((15, 170, 175), (0.2, 0.25), 0.07)  # inside the ball's ranges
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


def one_tile():
    return [tiles_over()[1]]


def test_one_tile_is_not_enough_and_five_go_on_by_themselves(setup):
    setup.freeze()
    setup.attunement.pick(one_tile())
    view = setup.view
    assert view.phase is AttunementPhase.FIND
    assert view.found_part == pytest.approx(0.2) and view.picks == 1
    assert setup.applied[-1].hue_center == 15  # the settings follow the picks
    setup.attunement.pick(tiles_over())  # three places, one already picked
    assert setup.view.picks == 3
    assert setup.view.phase is AttunementPhase.FIND
    setup.attunement.pick(tiles_over((0.5, 0.5), 0.03)[:2])
    view = setup.view
    assert view.picks == 5 and view.found_part == 1.0
    assert view.phase is AttunementPhase.TUNE
    assert view.alone_part == 0.0
    assert view.meter == pytest.approx(0.5)


def test_one_drag_over_five_tiles_goes_on_at_once(setup):
    setup.freeze()
    row = [(0.46 + 0.01 * i, 0.46, 0.47 + 0.01 * i, 0.5) for i in range(5)]
    setup.attunement.pick(row)
    assert setup.view.phase is AttunementPhase.TUNE


def test_the_same_tile_twice_counts_once(setup):
    setup.freeze()
    for _ in range(6):
        setup.attunement.pick(one_tile())
    assert setup.view.picks == 1
    assert setup.view.phase is AttunementPhase.FIND


def test_tiles_of_the_background_do_not_count_and_say_why(setup):
    setup.freeze()
    setup.attunement.pick(BACKGROUND)
    view = setup.view
    assert view.phase is AttunementPhase.FIND and view.picks == 0
    assert view.meter == 0.0 and "no color" in view.guidance
    assert setup.applied[-1] == VisionSettings()  # the starting settings
    setup.attunement.pick(tiles_over() + BACKGROUND)
    assert setup.view.picks == 3  # the background tile adds nothing


def tuned(setup):
    setup.freeze()
    setup.attunement.pick(tiles_over() + tiles_over((0.5, 0.5), 0.03)[:2])
    assert setup.view.phase is AttunementPhase.TUNE


def test_clicks_need_the_tuning_phase(setup):
    setup.freeze()
    with pytest.raises(AttunementError):
        setup.attunement.click(0.5, 0.5)
    with pytest.raises(AttunementError):
        setup.attunement.exclude(0.2, 0.25)


def test_five_clicks_on_a_ball_that_is_alone_finish_it(setup):
    tuned(setup)
    for count in range(1, 5):
        setup.attunement.click(0.5, 0.5)
        assert setup.view.alone_part == pytest.approx(count / 5)
        assert setup.view.phase is AttunementPhase.TUNE
    setup.attunement.click(0.5, 0.5)
    view = setup.view
    assert view.phase is AttunementPhase.DONE and view.alone_part == 1.0
    assert view.meter == 1.0 and setup.attunement.done


def test_another_region_holds_alone_back_until_it_is_dropped():
    setup = Setup(shaded_ball_frame(extras=[NEAR]))
    tuned(setup)
    view = setup.view
    assert view.other_regions == 1 and "Something else" in view.guidance
    before = setup.applied[-1]
    for _ in range(6):
        setup.attunement.click(0.5, 0.5)  # on the ball
    view = setup.view
    assert view.phase is AttunementPhase.TUNE
    assert view.alone_part == pytest.approx(0.8)
    setup.attunement.exclude(*OTHER_AT)
    view = setup.view
    assert view.other_regions == 0 and view.phase is AttunementPhase.DONE
    assert setup.applied[-1] != before  # the ranges are narrower


def test_a_region_of_the_same_color_cannot_be_dropped():
    setup = Setup(shaded_ball_frame(extras=[SAME]))
    tuned(setup)
    before = setup.applied[-1]
    for _ in range(6):
        setup.attunement.exclude(*OTHER_AT)
    view = setup.view
    assert view.phase is AttunementPhase.TUNE and view.alone_part <= 0.8
    assert "Pose again" in view.guidance
    assert setup.applied[-1] == before


def test_more_tiles_can_be_picked_while_tuning(setup):
    tuned(setup)
    setup.attunement.pick([(0.52, 0.5, 0.54, 0.52)])
    assert setup.view.phase is AttunementPhase.TUNE
    assert setup.view.picks == 6


def test_the_overlay_marks_the_wand_green_and_the_others_red():
    setup = Setup(shaded_ball_frame(extras=[NEAR]))
    tuned(setup)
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
    with pytest.raises(ValueError):
        setup.attunement.pick([(0.5, 0.5, 1.5, 0.6)])
    tuned(setup)
    with pytest.raises(ValueError):
        setup.attunement.click(1.5, 0.5)


def test_a_new_pose_discards_everything(setup):
    tuned(setup)
    setup.attunement.click(0.5, 0.5)
    setup.attunement.pose()
    view = setup.view
    assert view.phase is AttunementPhase.POSE
    assert view.picks == 0 and view.meter == 0.0
    assert setup.attunement.frozen_image() is None
    assert setup.applied[-1] == VisionSettings()
    setup.now += COUNTDOWN_S + 0.1
    setup.attunement.on_frame(TipDetection(0.0, False))
    setup.attunement.pick(one_tile())
    assert setup.view.picks == 1  # the places picked before are forgotten


def test_picks_and_the_picture_are_mirrored_when_the_view_is():
    frame = shaded_ball_frame((0.8, 0.5))
    mirrored = Setup(frame, mirror=True)
    mirrored.freeze()
    mirrored.attunement.pick(tiles_over((0.2, 0.5)))  # as the wizard sees it
    assert mirrored.view.found_part == pytest.approx(0.6)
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
    tuned(setup)
    assert setup.view.other_regions == 1
    assert setup.attunement.click_auto(0.5, 0.5) == "include"  # the ball
    assert setup.attunement.click_auto(0.55, 0.5) == "include"  # the ball
    assert setup.attunement.click_auto(*OTHER_AT) == "exclude"
    assert setup.view.other_regions == 0
    assert setup.view.phase is AttunementPhase.TUNE  # three clicks so far
    setup.attunement.click_auto(0.5, 0.5)
    setup.attunement.click_auto(0.5, 0.5)
    assert setup.view.phase is AttunementPhase.DONE
