# This file is part of mcav, a media playback library for Java
# Copyright (C) Brandon Li <https://brandonli.me/>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import argparse
import sys
import unittest
from collections.abc import Callable, Iterator
from contextlib import redirect_stderr
from io import StringIO
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import numpy
import pytest

import mcv2_reference
import mcv2_tools

PROGRAM: str = "mcv2_tools.py"

WINDOW: tuple[int, int] = (129, 73)
VIDEO_WIDTH: int = 15
VIDEO_HEIGHT: int = 9

MIDDLE_PIXEL: tuple[int, int] = (36, 64)
MIDDLE_TEXEL: tuple[int, int] = (4, 7)

FIRST_PAGE: bytes = b"first"
SECOND_PAGE: bytes = b"second"

WHITE: tuple[int, int, int] = (255, 255, 255)

LABEL: str = "frame 1"

MERGE_EVERY: int = 3
TWO_UNSEEN: int = 2
P_FRAME_ORDINALS: range = range(1, 8)

SLOTS: int = 8
MERGED_STREAM: list[bytes] = [
    mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, frame_id, 1, {}) for frame_id in range(1, 7)
]
KEY_RELATIVE_STREAM: list[bytes] = [
    mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, frame_id, 1, {}) for frame_id in range(1, 10)
]
THIRD_KEYFRAME: bytes = mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, 3, 3, {})

AFTER_UNSEEN_FRAME: int = 4
RENDER_AFTER_UNSEEN: int = 3

DEBUG_SCREEN: tuple[int, int] = (129, 96)
DEBUG_READ_ROW: int = 75
DEBUG_SLOT_ZERO_X: int = 19
DEBUG_SLOT_ONE_X: int = 43
DEBUG_DECISION_X: int = 67

GREEN: tuple[int, int, int] = (0, 255, 0)
RED: tuple[int, int, int] = (255, 0, 0)
BLUE: tuple[int, int, int] = (0, 0, 255)

DEBUG_VIEW_DISABLED: str = "const bool MCV2_DEBUG_VIEW = false;"
DEBUG_VIEW_ENABLED: str = "const bool MCV2_DEBUG_VIEW = true;"

DEBUG_RENDER_COUNT: int = 2


class ShaderCadenceTest(unittest.TestCase):
    def setUp(self) -> None:
        window: Any = patch.object(mcv2_tools, "shader_check_screen", WINDOW)
        window.start()
        self.addCleanup(window.stop)

        self.last: numpy.ndarray = numpy.zeros((VIDEO_HEIGHT, VIDEO_WIDTH, mcv2_tools.CHANNELS), numpy.uint8)
        self.current: numpy.ndarray = self.last.copy()
        self.current[MIDDLE_TEXEL] = WHITE

    def test_should_upload_a_whole_frame_before_its_first_render_by_default(self) -> None:
        schedule: list[tuple[list[bytes], bool]] = mcv2_tools.shader_check_schedule([FIRST_PAGE, SECOND_PAGE], False, 3)
        self.assertEqual([([FIRST_PAGE, SECOND_PAGE], True), ([], False), ([], False)], schedule)

    def test_should_upload_one_page_before_its_renders_and_complete_the_frame_with_the_last_page(self) -> None:
        schedule: list[tuple[list[bytes], bool]] = mcv2_tools.shader_check_schedule([FIRST_PAGE, SECOND_PAGE], True, 2)
        self.assertEqual([([FIRST_PAGE], False), ([], False), ([SECOND_PAGE], True), ([], False)], schedule)

    def test_should_leave_every_third_p_frame_unseen(self) -> None:
        unseen: list[int] = [ordinal for ordinal in P_FRAME_ORDINALS if mcv2_tools.shader_check_is_unseen(ordinal, MERGE_EVERY, 1)]
        self.assertEqual([3, 6], unseen)

    def test_should_leave_two_p_frames_in_a_row_unseen_from_every_third(self) -> None:
        unseen: list[int] = [
            ordinal for ordinal in P_FRAME_ORDINALS if mcv2_tools.shader_check_is_unseen(ordinal, MERGE_EVERY, TWO_UNSEEN)
        ]
        self.assertEqual([3, 4, 6, 7], unseen)

    def test_should_leave_no_frame_unseen_without_merges(self) -> None:
        unseen: list[int] = [ordinal for ordinal in P_FRAME_ORDINALS if mcv2_tools.shader_check_is_unseen(ordinal, 0, 1)]
        self.assertEqual([], unseen)

    def test_should_render_the_frame_after_an_unseen_one_over_its_pages(self) -> None:
        chain: FakeChain = FakeChain([True, True, True, True, True])
        check: mcv2_tools.ShaderStreamCheck = self.create_merging_check(chain)
        for index, frame in enumerate(MERGED_STREAM):
            check.check_frame(index, frame)

        rendered: list[bytes] = chain.rendered[RENDER_AFTER_UNSEEN]
        expected: list[bytes] = mcv2_tools.make_pages(MERGED_STREAM[0], mcv2_tools.SHADER_CHECK_STREAM_ID) + mcv2_tools.make_pages(
            MERGED_STREAM[AFTER_UNSEEN_FRAME], mcv2_tools.SHADER_CHECK_STREAM_ID
        )
        self.assertEqual(expected, rendered)
        self.assertEqual(5, check.renders)
        self.assertEqual(1, check.unseen)
        self.assertEqual(0, check.wrong)

    def test_should_count_every_p_frame_the_chain_skips_after_an_unseen_frame(self) -> None:
        chain: FakeChain = FakeChain([True, True, True, False, False])
        check: mcv2_tools.ShaderStreamCheck = self.create_merging_check(chain)
        for index, frame in enumerate(MERGED_STREAM):
            check.check_frame(index, frame)

        self.assertEqual(2, check.wrong)
        self.assertEqual(3, check.decoded)

    def test_should_expect_the_chain_to_skip_a_p_frame_whose_reference_was_dropped(self) -> None:
        frames: list[bytes] = [
            mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, 1, 1, {}),
            mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, 2, 1, {}),
            mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, 3, 3, {}),
            mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, 4, 3, {}),
        ]
        chain: FakeChain = FakeChain([True, True, False])
        arguments: argparse.Namespace = argparse.Namespace(
            drop=3, slots=SLOTS, split_uploads=False, renders_per_frame=1, merge_uploads=0, unseen_frames=1
        )
        check: mcv2_tools.ShaderStreamCheck = mcv2_tools.ShaderStreamCheck(None, arguments)
        check.chain = chain
        for index, frame in enumerate(frames):
            check.check_frame(index, frame)

        self.assertEqual(3, check.renders)
        self.assertEqual(2, check.decoded)
        self.assertEqual(1, check.skipped)
        self.assertEqual(0, check.wrong)

    def test_should_expect_the_chain_to_decode_a_second_frame_only_when_the_client_can(self) -> None:
        ahead: int = 1 + mcv2_reference.ID_HALF_RANGE
        far_keyframe: bytes = mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, ahead, ahead, {})
        far_p_frame: bytes = mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, ahead, 1, {})
        wider_keyframe: bytes = mcv2_reference.pack_frame(VIDEO_WIDTH + 1, VIDEO_HEIGHT, 2, 2, {})
        second_frames: tuple[tuple[str, bytes, bool], ...] = (
            ("a keyframe half the id range ahead", far_keyframe, True),
            ("the first keyframe again", MERGED_STREAM[0], False),
            ("a P frame half the id range ahead", far_p_frame, False),
            ("a keyframe of another size", wider_keyframe, False),
        )
        for name, frame, decodable in second_frames:
            with self.subTest(frame=name):
                check: mcv2_tools.ShaderStreamCheck = self.create_stream_check(FakeChain([True, decodable]), SLOTS)
                check.check_frame(0, MERGED_STREAM[0])
                check.check_frame(1, frame)

                self.assertEqual(2, check.renders)
                self.assertEqual(0, check.wrong)

    def test_should_expect_the_chain_to_skip_a_frame_with_more_pages_than_slots(self) -> None:
        check: mcv2_tools.ShaderStreamCheck = self.create_stream_check(FakeChain([True, False]), 1)
        check.check_frame(0, MERGED_STREAM[0])
        pages: list[bytes] = mcv2_tools.make_pages(MERGED_STREAM[1], mcv2_tools.SHADER_CHECK_STREAM_ID)
        with patch.object(mcv2_tools, "make_pages", return_value=pages + pages):
            check.check_frame(1, MERGED_STREAM[1])

        self.assertEqual(2, check.renders)
        self.assertEqual(0, check.wrong)

    def test_should_expect_every_render_of_a_client_that_renders_every_third_send_to_decode(self) -> None:
        check: mcv2_tools.ShaderStreamCheck = self.create_merging_check(FakeChain([True] * 5))
        check.arguments.unseen_frames = TWO_UNSEEN
        self.send_frames(check, KEY_RELATIVE_STREAM)

        result: tuple[int, int, int, int | None, int | None, int] = self.stream_check_result(check)
        self.assertEqual((5, 0, 0, 1, 9, 5), result)

    def test_should_expect_a_first_render_to_decode_an_unseen_keyframe_and_then_the_p_frame_after_it(self) -> None:
        check: mcv2_tools.ShaderStreamCheck = self.create_stream_check(FakeChain([True]), SLOTS)
        for frame in KEY_RELATIVE_STREAM[:2]:
            pages: list[bytes] = mcv2_tools.make_pages(frame, mcv2_tools.SHADER_CHECK_STREAM_ID)
            check.see_unseen(frame, pages)

        check.check_frame(2, KEY_RELATIVE_STREAM[2])

        result: tuple[int, int, int, int | None, int | None, int] = self.stream_check_result(check)
        self.assertEqual((1, 0, 0, 1, 3, 1), result)

    def test_should_expect_a_duplicate_render_to_keep_the_p_frame_and_not_roll_back_to_the_keyframe(self) -> None:
        cases: tuple[tuple[bool, list[bool], tuple[int, int, int, int | None, int | None, int]], ...] = (
            (False, [True, False, True, False, True, False], (3, 3, 0, 1, 3, 6)),
            (True, [True, False, True, True, True, False], (3, 2, 1, 1, 3, 6)),
        )
        for duplicate_decoded, decisions, expected in cases:
            with self.subTest(duplicate_decoded=duplicate_decoded):
                check: mcv2_tools.ShaderStreamCheck = self.create_stream_check(FakeChain(decisions), SLOTS)
                check.arguments.renders_per_frame = 2
                self.send_frames(check, KEY_RELATIVE_STREAM[:3])

                result: tuple[int, int, int, int | None, int | None, int] = self.stream_check_result(check)
                self.assertEqual(expected, result)

    def test_should_expect_the_p_frames_of_a_new_keyframe_after_an_unseen_p_frame(self) -> None:
        check: mcv2_tools.ShaderStreamCheck = self.create_stream_check(FakeChain([True, True, True, True, False]), SLOTS)
        frames: list[bytes] = [KEY_RELATIVE_STREAM[0], KEY_RELATIVE_STREAM[1], THIRD_KEYFRAME]
        self.send_frames(check, frames)

        unseen_frame: bytes = mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, 4, 3, {})
        pages: list[bytes] = mcv2_tools.make_pages(unseen_frame, mcv2_tools.SHADER_CHECK_STREAM_ID)
        check.see_unseen(unseen_frame, pages)

        current_keyframe_p_frame: bytes = mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, 5, 3, {})
        previous_keyframe_p_frame: bytes = KEY_RELATIVE_STREAM[5]
        check.check_frame(4, current_keyframe_p_frame)
        check.check_frame(5, previous_keyframe_p_frame)

        result: tuple[int, int, int, int | None, int | None, int] = self.stream_check_result(check)
        self.assertEqual((4, 1, 0, 3, 5, 5), result)

    def test_should_expect_the_chain_to_skip_a_frame_over_its_bank(self) -> None:
        check: mcv2_tools.ShaderStreamCheck = self.create_stream_check(FakeChain([True, False, True, False]), 3)
        fourth_keyframe: bytes = mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, 4, 4, {})
        frames: list[bytes] = [KEY_RELATIVE_STREAM[0], KEY_RELATIVE_STREAM[1], THIRD_KEYFRAME, fourth_keyframe]
        page_counts: tuple[int, ...] = (1, 2, 2, 3)
        for index, (frame, page_count) in enumerate(zip(frames, page_counts)):
            pages: list[bytes] = mcv2_tools.make_pages(frame, mcv2_tools.SHADER_CHECK_STREAM_ID)
            with patch.object(mcv2_tools, "make_pages", return_value=pages * page_count):
                check.check_frame(index, frame)

        result: tuple[int, int, int, int | None, int | None, int] = self.stream_check_result(check)
        self.assertEqual((2, 2, 0, 3, 3, 4), result)

    def test_should_place_the_p_bank_after_the_key_bank_in_the_strip_of_an_854_by_480_window(self) -> None:
        key_slots: int = 4
        window_width: int = 854
        window_height: int = 480
        first_slot: int = 0
        key_page: bytes = self.create_numbered_page(KEY_RELATIVE_STREAM[0], 3)
        p_page: bytes = self.create_numbered_page(KEY_RELATIVE_STREAM[1], 3)
        p_slot: int = mcv2_tools.shader_check_slot(p_page, first_slot, key_slots)
        self.assertEqual(7, p_slot)

        key_slot: int = mcv2_tools.shader_check_slot(key_page, first_slot, key_slots)
        self.assertEqual(3, key_slot)

        key_first_row: int = mcv2_tools.shader_check_slot_row(key_slot, window_width)
        self.assertEqual(15, key_first_row)

        p_first_row: int = mcv2_tools.shader_check_slot_row(p_slot, window_width)
        next_slot_first_row: int = mcv2_tools.shader_check_slot_row(p_slot + 1, window_width)
        p_rows: list[int] = list(range(p_first_row, next_slot_first_row))
        self.assertEqual([35, 36, 37, 38, 39], p_rows)

        single_screen_rows: int = mcv2_tools.shader_check_strip_rows(SLOTS, 1, window_width)
        self.assertEqual(41, single_screen_rows)
        self.assertLess(single_screen_rows, window_height)

        screens: int = 8
        total_slots: int = SLOTS * screens
        multiple_screen_rows: int = mcv2_tools.shader_check_strip_rows(total_slots, screens, window_width)
        self.assertEqual(328, multiple_screen_rows)
        self.assertLess(multiple_screen_rows, window_height)

    def test_should_split_the_slots_like_the_java_configuration(self) -> None:
        cases: tuple[tuple[int, int, int], ...] = (
            (1, 320, 180),
            (3, 320, 180),
            (8, 640, 360),
            (8, 3328, 3328),
            (8, 4096, 4096),
            (4, 4096, 4096),
        )
        key_slots: list[int] = [mcv2_tools.shader_check_key_slots(slots, width, height) for slots, width, height in cases]
        self.assertEqual([1, 2, 4, 5, 7, 4], key_slots)

    def test_should_draw_the_middle_of_the_picture_in_the_middle_of_the_window(self) -> None:
        positions: tuple[numpy.ndarray, ...]
        texels: tuple[numpy.ndarray, ...]
        positions, texels = mcv2_tools.shader_check_wall_texels(VIDEO_WIDTH, VIDEO_HEIGHT)
        pixels: list[tuple[int, int]] = list(zip(positions[0].tolist(), positions[1].tolist()))
        middle: int = pixels.index(MIDDLE_PIXEL)
        texel: tuple[int, int] = (int(texels[0][middle]), int(texels[1][middle]))
        self.assertEqual(MIDDLE_TEXEL, texel)

    def test_should_leave_the_pixels_beside_the_wall_out(self) -> None:
        positions: tuple[numpy.ndarray, ...]
        positions, _ = mcv2_tools.shader_check_wall_texels(VIDEO_WIDTH, VIDEO_HEIGHT)
        pixels: set[tuple[int, int]] = set(zip(positions[0].tolist(), positions[1].tolist()))
        self.assertNotIn((0, 0), pixels)

    def test_should_accept_a_wall_that_shows_the_current_picture(self) -> None:
        check: mcv2_tools.ShaderStreamCheck = self.create_check(self.current)
        check.check_wall(LABEL)
        self.assertEqual(1, check.walls)
        self.assertEqual(0, check.walls_differ)

    def test_should_count_a_wall_that_still_shows_the_last_picture(self) -> None:
        check: mcv2_tools.ShaderStreamCheck = self.create_check(self.last)
        check.check_wall(LABEL)
        self.assertEqual(1, check.walls_differ)

    def test_should_count_a_decoded_picture_that_differs_from_the_reference_as_wrong(self) -> None:
        check: mcv2_tools.ShaderStreamCheck = mcv2_tools.ShaderStreamCheck(None, argparse.Namespace())
        check.check_picture(LABEL, self.current, self.last)

        self.assertEqual(1, check.wrong)

    def test_should_count_skipped_renders_and_only_a_skip_that_changed_the_shown_picture_as_wrong(self) -> None:
        check: mcv2_tools.ShaderStreamCheck = mcv2_tools.ShaderStreamCheck(None, argparse.Namespace())
        check.check_skipped(LABEL, self.current)
        check.shown = self.last
        check.check_skipped(LABEL, self.last)
        self.assertEqual(0, check.wrong)

        check.check_skipped(LABEL, self.current)
        self.assertEqual(1, check.wrong)
        self.assertEqual(3, check.skipped)

    def test_should_refuse_a_check_without_renders(self) -> None:
        arguments: list[str] = [PROGRAM, "shader_check", "stream.mcs", "--renders-per-frame", "0"]
        with patch.object(sys, "argv", arguments), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as status:
            mcv2_tools.main()
        self.assertEqual(2, status.exception.code)

    def test_should_refuse_merges_without_a_rendered_p_frame_between_them(self) -> None:
        arguments: list[str] = [PROGRAM, "shader_check", "stream.mcs", "--merge-uploads", "2", "--unseen-frames", "2"]
        with patch.object(sys, "argv", arguments), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as status:
            mcv2_tools.main()
        self.assertEqual(2, status.exception.code)

    def test_should_start_a_check_with_the_least_renders_unseen_frames_and_merges(self) -> None:
        for options in ((), ("--merge-uploads", "2")):
            with self.subTest(options=options), self.assertRaises(ShaderCheckStarted):
                self.start_check(*options)

    def test_should_show_each_new_keyframe_on_a_screen_without_p_slots(self) -> None:
        check: mcv2_tools.ShaderStreamCheck = self.create_stream_check(FakeChain([True, True, True]), 1)
        frames: list[bytes] = [mcv2_reference.pack_frame(VIDEO_WIDTH, VIDEO_HEIGHT, frame_id, frame_id, {}) for frame_id in range(3)]
        self.send_frames(check, frames)

        result: tuple[int, int, int, int | None, int | None, int] = self.stream_check_result(check)
        self.assertEqual((3, 0, 0, 2, 2, 3), result)

    def stream_check_result(self, check: mcv2_tools.ShaderStreamCheck) -> tuple[int, int, int, int | None, int | None, int]:
        return (check.decoded, check.skipped, check.wrong, check.key_id, check.last_id, check.renders)

    def send_frames(self, check: mcv2_tools.ShaderStreamCheck, frames: list[bytes]) -> None:
        for index, frame in enumerate(frames):
            check.check_frame(index, frame)

    def create_numbered_page(self, frame: bytes, page_number: int) -> bytes:
        first_page: bytes = mcv2_tools.make_pages(frame, mcv2_tools.SHADER_CHECK_STREAM_ID)[0]
        page: bytearray = bytearray(first_page)
        for bit in range(mcv2_tools.SHADER_CHECK_PAGE_NUMBER_BITS):
            symbol_bit: int = mcv2_tools.SHADER_CHECK_PAGE_NUMBER_FIRST_BIT + bit
            symbol_index: int = symbol_bit // mcv2_tools.SYMBOL_BITS
            symbol_offset: int = symbol_bit % mcv2_tools.SYMBOL_BITS
            symbol_mask: int = 1 << symbol_offset
            page_number_bit: int = page_number >> bit & 1
            cleared_symbol: int = page[symbol_index] & ~symbol_mask
            symbol_value: int = cleared_symbol | (page_number_bit << symbol_offset)
            page[symbol_index] = symbol_value

        return bytes(page)

    def start_check(self, *options: str) -> None:
        arguments: list[str] = [PROGRAM, "shader_check", "stream.mcs", *options]
        with (
            patch.object(sys, "argv", arguments),
            patch.object(mcv2_tools, "shader_check_screen", mcv2_tools.shader_check_screen),
            patch.object(mcv2_tools, "shader_check_create_context", side_effect=ShaderCheckStarted),
            redirect_stderr(StringIO()),
        ):
            mcv2_tools.main()

    def create_merging_check(self, chain: "FakeChain") -> mcv2_tools.ShaderStreamCheck:
        arguments: argparse.Namespace = argparse.Namespace(
            drop=0, slots=SLOTS, split_uploads=False, renders_per_frame=1, merge_uploads=MERGE_EVERY, unseen_frames=1
        )
        check: mcv2_tools.ShaderStreamCheck = mcv2_tools.ShaderStreamCheck(None, arguments)
        check.chain = chain
        return check

    def create_stream_check(self, chain: "FakeChain", slots: int) -> mcv2_tools.ShaderStreamCheck:
        arguments: argparse.Namespace = argparse.Namespace(
            drop=0, slots=slots, split_uploads=False, renders_per_frame=1, merge_uploads=0, unseen_frames=1
        )
        check: mcv2_tools.ShaderStreamCheck = mcv2_tools.ShaderStreamCheck(None, arguments)
        check.chain = chain
        return check

    def create_check(self, drawn: numpy.ndarray) -> mcv2_tools.ShaderStreamCheck:
        positions: tuple[numpy.ndarray, ...]
        texels: tuple[numpy.ndarray, ...]
        positions, texels = mcv2_tools.shader_check_wall_texels(VIDEO_WIDTH, VIDEO_HEIGHT)
        screen: numpy.ndarray = numpy.zeros((WINDOW[1], WINDOW[0], mcv2_tools.RGBA_CHANNELS), numpy.uint8)
        screen[positions[0], positions[1], : mcv2_tools.CHANNELS] = drawn[texels]
        check: mcv2_tools.ShaderStreamCheck = mcv2_tools.ShaderStreamCheck(None, argparse.Namespace())
        check.text = SimpleNamespace()
        check.wall = (positions, texels)
        check.chain = SimpleNamespace(main=SimpleNamespace(read=screen.tobytes))
        check.shown = self.current
        return check


class FakeChain:
    def __init__(self, decisions: list[bool]) -> None:
        self.width: int = VIDEO_WIDTH
        self.height: int = VIDEO_HEIGHT
        self.decisions: list[bool] = decisions
        self.rendered: list[list[bytes]] = []

    def show(self, pages: list[bytes]) -> None:
        self.rendered.append(pages)

    def render_frame(self) -> tuple[bool, numpy.ndarray]:
        decoded: bool = self.decisions.pop(0)
        picture: numpy.ndarray = numpy.zeros((VIDEO_HEIGHT, VIDEO_WIDTH, mcv2_tools.CHANNELS), numpy.uint8)
        return (decoded, picture)


class ShaderCheckStarted(Exception):
    pass


@pytest.fixture
def debug_chain() -> Iterator[mcv2_tools.ShaderChain]:
    pytest.importorskip("moderngl")
    original_generated: Callable[[int, int, int], dict[str, str]] = mcv2_tools.shader_check_generated

    def generate_debug_includes(width: int, height: int, slots: int) -> dict[str, str]:
        includes: dict[str, str] = original_generated(width, height, slots)
        includes[mcv2_tools.CONFIGURATION_INCLUDE] = includes[mcv2_tools.CONFIGURATION_INCLUDE].replace(
            DEBUG_VIEW_DISABLED, DEBUG_VIEW_ENABLED
        )
        return includes

    try:
        context: Any = mcv2_tools.shader_check_create_context(mcv2_tools.EGL_BACKEND)
    except Exception:
        context = mcv2_tools.shader_check_create_context(None)

    try:
        with (
            patch.object(mcv2_tools, "shader_check_screen", DEBUG_SCREEN),
            patch.object(mcv2_tools, "shader_check_generated", generate_debug_includes),
        ):
            chain: mcv2_tools.ShaderChain = mcv2_tools.ShaderChain(context, 1, 1, 2)
            yield chain
    finally:
        context.release()


@pytest.fixture
def bank_pages() -> tuple[list[bytes], list[bytes]]:
    key_pages: list[bytes] = mcv2_reference.make_pages(
        mcv2_reference.pack_frame(1, 1, 1, 1, {}), mcv2_tools.SHADER_CHECK_STREAM_ID
    )
    predicted_pages: list[bytes] = mcv2_reference.make_pages(
        mcv2_reference.pack_frame(1, 1, 2, 1, {}), mcv2_tools.SHADER_CHECK_STREAM_ID
    )
    return key_pages, predicted_pages


@pytest.mark.parametrize(
    ("page_bank_indexes", "expected_slot_colors"),
    (
        pytest.param((0,), (GREEN, RED), id="A-key-pages"),
        pytest.param((0, 1), (GREEN, GREEN), id="B-key-then-P-pages"),
        pytest.param((1,), (RED, GREEN), id="C-P-pages"),
    ),
)
def test_should_paint_each_slot_square_by_the_page_in_its_slot(
    debug_chain: mcv2_tools.ShaderChain,
    bank_pages: tuple[list[bytes], list[bytes]],
    page_bank_indexes: tuple[int, ...],
    expected_slot_colors: tuple[tuple[int, int, int], tuple[int, int, int]],
) -> None:
    pages: list[bytes] = [page for bank_index in page_bank_indexes for page in bank_pages[bank_index]]
    debug_chain.show(pages)

    rendered_slot_colors: list[tuple[tuple[int, ...], ...]] = []
    for _ in range(DEBUG_RENDER_COUNT):
        debug_chain.render_frame()
        slot_colors: tuple[tuple[int, ...], ...] = read_debug_square_colors(
            debug_chain, (DEBUG_SLOT_ZERO_X, DEBUG_SLOT_ONE_X)
        )
        rendered_slot_colors.append(slot_colors)

    assert rendered_slot_colors == [expected_slot_colors] * DEBUG_RENDER_COUNT


@pytest.mark.parametrize(
    ("page_bank_indexes", "expected_decision_colors"),
    (
        pytest.param((0,), (GREEN, BLUE), id="A-key-pages"),
        pytest.param((0, 1), (GREEN, BLUE), id="B-key-then-P-pages"),
        pytest.param((1,), (BLUE, BLUE), id="C-P-pages"),
    ),
)
def test_should_paint_the_decision_square_by_either_banks_page(
    debug_chain: mcv2_tools.ShaderChain,
    bank_pages: tuple[list[bytes], list[bytes]],
    page_bank_indexes: tuple[int, ...],
    expected_decision_colors: tuple[tuple[int, int, int], tuple[int, int, int]],
) -> None:
    pages: list[bytes] = [page for bank_index in page_bank_indexes for page in bank_pages[bank_index]]
    debug_chain.show(pages)

    rendered_decision_colors: list[tuple[int, ...]] = []
    for _ in range(DEBUG_RENDER_COUNT):
        debug_chain.render_frame()
        decision_colors: tuple[tuple[int, ...], ...] = read_debug_square_colors(debug_chain, (DEBUG_DECISION_X,))
        rendered_decision_colors.append(decision_colors[0])

    assert rendered_decision_colors == list(expected_decision_colors)


def read_debug_square_colors(chain: mcv2_tools.ShaderChain, square_x_positions: tuple[int, ...]) -> tuple[tuple[int, ...], ...]:
    screen: numpy.ndarray = numpy.frombuffer(chain.main.read(), numpy.uint8).reshape(
        DEBUG_SCREEN[1], DEBUG_SCREEN[0], mcv2_tools.RGBA_CHANNELS
    )[::-1]
    return tuple(
        tuple(int(channel) for channel in screen[DEBUG_READ_ROW, x, : mcv2_tools.CHANNELS])
        for x in square_x_positions
    )


if __name__ == "__main__":
    unittest.main()
