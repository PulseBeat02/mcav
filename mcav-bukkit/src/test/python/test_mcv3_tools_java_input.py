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
import hashlib
import struct
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

import numpy

import mcv3_tools


class GoldenPage(NamedTuple):
    frame: bytes
    flags: int
    reference_id: int
    crc: int


PREDICTED_PAGE: GoldenPage = GoldenPage(
    bytes.fromhex("4d43563303000000200020000500000003000000010000000000000001000000000000000000000002000000000a141e"), 0, 3, 2565548807
)
KEYFRAME_PAGE: GoldenPage = GoldenPage(
    bytes.fromhex("4d43563303000000200020000500000005000000010000000000000001000000000000000000000002000000000a141e"), 1, 5, 3851546754
)

STREAM_ID: int = 7
FRAME_ID: int = 5
NUMBER: int = 0
COUNT: int = 1

OLD_PAGE_MAGIC: bytes = b"MCP1"
UNKNOWN_FLAGS: int = 2
LAST_SYMBOL_PADDING_BIT: int = 1 << (mcv3_tools.SYMBOL_BITS - 1)

COUNT_FORMAT: str = "<I"
DIMENSIONS_FORMAT: str = "<HH"

STREAM: str = "some folder/stream.mcs"
CLASSPATH: str = "first.jar:second.jar"
CLASSPATH_FILE_TEXT: str = "file-one.jar:file-two.jar\n"
CLASSPATH_FILE_VALUE: str = "file-one.jar:file-two.jar"

FIRST_COLORS: bytes = bytes(range(6))
LAST_COLORS: bytes = bytes(range(6, 12))
WRONG_DIGEST: str = "0" * 64

OUTPUT_ARGUMENT_INDEX: int = 2
USAGE_EXIT_CODE: int = 2


class StripPageTest(unittest.TestCase):
    def test_should_read_a_predicted_page_whose_crc_the_java_encoder_wrote(self) -> None:
        symbols: numpy.ndarray = golden_symbols(PREDICTED_PAGE)
        header: mcv3_tools.PageHeader = mcv3_tools.strip_check_read_strip_page(symbols)
        expected: mcv3_tools.PageHeader = golden_header(PREDICTED_PAGE)
        self.assertEqual(expected, header)

    def test_should_read_a_keyframe_page_whose_crc_the_java_encoder_wrote(self) -> None:
        symbols: numpy.ndarray = golden_symbols(KEYFRAME_PAGE)
        header: mcv3_tools.PageHeader = mcv3_tools.strip_check_read_strip_page(symbols)
        expected: mcv3_tools.PageHeader = golden_header(KEYFRAME_PAGE)
        self.assertEqual(expected, header)

    def test_should_return_the_frame_bytes_behind_the_page_header(self) -> None:
        symbols: numpy.ndarray = golden_symbols(PREDICTED_PAGE)
        header: mcv3_tools.PageHeader = mcv3_tools.strip_check_read_strip_page(symbols)
        raw: bytes = mcv3_tools.strip_check_read_page_bytes(symbols, header)
        payload: bytes = raw[mcv3_tools.PAGE_HEADER.size :]
        self.assertEqual(PREDICTED_PAGE.frame, payload)

    def test_should_reject_a_page_with_the_previous_magic(self) -> None:
        symbols: numpy.ndarray = golden_symbols(PREDICTED_PAGE, magic=OLD_PAGE_MAGIC)
        with self.assertRaisesRegex(ValueError, "not supported"):
            mcv3_tools.strip_check_read_strip_page(symbols)

    def test_should_reject_a_page_with_an_unknown_flag(self) -> None:
        symbols: numpy.ndarray = golden_symbols(PREDICTED_PAGE._replace(flags=UNKNOWN_FLAGS))
        with self.assertRaisesRegex(ValueError, "not supported"):
            mcv3_tools.strip_check_read_strip_page(symbols)

    def test_should_reject_a_page_whose_crc_differs(self) -> None:
        symbols: numpy.ndarray = golden_symbols(PREDICTED_PAGE._replace(crc=PREDICTED_PAGE.crc + 1))
        with self.assertRaisesRegex(ValueError, "CRC"):
            mcv3_tools.strip_check_read_strip_page(symbols)

    def test_should_reject_a_page_that_numbers_itself_past_its_count(self) -> None:
        symbols: numpy.ndarray = golden_symbols(PREDICTED_PAGE, number=COUNT)
        with self.assertRaisesRegex(ValueError, "metadata"):
            mcv3_tools.strip_check_read_strip_page(symbols)

    def test_should_reject_a_page_whose_symbol_padding_is_not_zero(self) -> None:
        symbols: numpy.ndarray = golden_symbols(PREDICTED_PAGE)
        symbols[-1] |= LAST_SYMBOL_PADDING_BIT
        with self.assertRaisesRegex(ValueError, "padding"):
            mcv3_tools.strip_check_read_strip_page(symbols)

    def test_should_reject_a_truncated_page_header(self) -> None:
        symbols: numpy.ndarray = numpy.zeros(mcv3_tools.STRIP_CHECK_HEADER_SYMBOLS - 1, numpy.uint8)
        with self.assertRaisesRegex(ValueError, "truncated"):
            mcv3_tools.strip_check_read_strip_page(symbols)


class JavaPagesTest(unittest.TestCase):
    def test_should_split_the_pages_file_into_the_pages_of_each_frame(self) -> None:
        data: bytes = pages_file([[b"ab", b"c"], [], [b"def"]])
        groups: list[list[bytes]] = list(mcv3_tools.shader_check_page_groups(data))
        self.assertEqual([[b"ab", b"c"], [], [b"def"]], groups)


class JavaPicturesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.frames: list[bytes] = [sized_frame(2, 1), sized_frame(1, 1), sized_frame(1, 2)]
        self.digests: list[str] = [digest_of(FIRST_COLORS), mcv3_tools.REJECTED_TOKEN, digest_of(LAST_COLORS)]

    def test_should_take_the_pictures_of_accepted_frames_and_none_for_rejected_ones(self) -> None:
        tools: FakeTools = FakeTools(FIRST_COLORS + LAST_COLORS, report_of(self.digests))
        pictures: list[numpy.ndarray | None] = self.read_pictures(tools)
        first: numpy.ndarray | None = pictures[0]
        rejected: numpy.ndarray | None = pictures[1]
        last: numpy.ndarray | None = pictures[2]
        self.assertIsNotNone(first)
        self.assertEqual((1, 2, mcv3_tools.CHANNELS), first.shape)
        self.assertEqual(FIRST_COLORS, first.tobytes())
        self.assertIsNone(rejected)
        self.assertIsNotNone(last)
        self.assertEqual((2, 1, mcv3_tools.CHANNELS), last.shape)
        self.assertEqual(LAST_COLORS, last.tobytes())

    def test_should_ask_the_java_tools_for_the_digests_and_the_pictures_of_the_archive(self) -> None:
        tools: FakeTools = FakeTools(FIRST_COLORS + LAST_COLORS, report_of(self.digests))
        self.read_pictures(tools)
        command: tuple[str, ...] = (tools.arguments[0], tools.arguments[1], tools.arguments[-1])
        self.assertEqual((mcv3_tools.DIGESTS_COMMAND, mcv3_tools.RGB_FLAG, STREAM), command)

    def test_should_fail_when_a_picture_does_not_match_its_listed_digest(self) -> None:
        self.digests[0] = WRONG_DIGEST
        tools: FakeTools = FakeTools(FIRST_COLORS + LAST_COLORS, report_of(self.digests))
        with self.assertRaisesRegex(ValueError, "digest"):
            self.read_pictures(tools)

    def test_should_fail_when_the_report_lists_fewer_frames_than_the_archive_holds(self) -> None:
        tools: FakeTools = FakeTools(FIRST_COLORS + LAST_COLORS, report_of(self.digests[:-1]))
        with self.assertRaises(ValueError):
            self.read_pictures(tools)

    def read_pictures(self, tools: "FakeTools") -> list[numpy.ndarray | None]:
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(mcv3_tools, "shader_check_run_tools", tools):
                return mcv3_tools.shader_check_java_pictures(CLASSPATH, STREAM, self.frames, Path(directory))


class ToolsClasspathTest(unittest.TestCase):
    def setUp(self) -> None:
        self.parser: argparse.ArgumentParser = argparse.ArgumentParser()

    def test_should_prefer_the_classpath_option_over_the_classpath_file(self) -> None:
        classpath: str = mcv3_tools.shader_check_tools_classpath(self.parser, CLASSPATH)
        self.assertEqual(CLASSPATH, classpath)

    def test_should_read_the_classpath_file_when_no_option_is_given(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root: Path = Path(directory)
            path: Path = root / mcv3_tools.MCV3_TOOLS_CLASSPATH_PATH
            path.parent.mkdir(parents=True)
            path.write_text(CLASSPATH_FILE_TEXT)
            with patch.object(mcv3_tools, "REPOSITORY_ROOT", root):
                classpath: str = mcv3_tools.shader_check_tools_classpath(self.parser, None)

        self.assertEqual(CLASSPATH_FILE_VALUE, classpath)

    def test_should_exit_with_the_usage_status_when_the_classpath_file_is_missing(self) -> None:
        errors: StringIO = StringIO()
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(mcv3_tools, "REPOSITORY_ROOT", Path(directory)),
                redirect_stderr(errors),
                self.assertRaises(SystemExit) as raised,
            ):
                mcv3_tools.shader_check_tools_classpath(self.parser, None)

        self.assertEqual(USAGE_EXIT_CODE, raised.exception.code)
        self.assertIn("writeMcv3ToolsClasspath", errors.getvalue())


class FakeTools:
    def __init__(self, colors: bytes, report: str) -> None:
        self.colors: bytes = colors
        self.report: str = report
        self.arguments: tuple[str, ...] = ()

    def __call__(self, classpath: str, *arguments: str) -> str:
        self.arguments = arguments
        output: Path = Path(arguments[OUTPUT_ARGUMENT_INDEX])
        output.write_bytes(self.colors)
        return self.report


def golden_header(golden: GoldenPage) -> mcv3_tools.PageHeader:
    return mcv3_tools.PageHeader(
        mcv3_tools.PAGE_MAGIC,
        mcv3_tools.PAGE_VERSION,
        mcv3_tools.SYMBOL_BITS,
        golden.flags,
        STREAM_ID,
        FRAME_ID,
        NUMBER,
        COUNT,
        golden.reference_id,
        len(golden.frame),
        golden.crc,
    )


def golden_symbols(golden: GoldenPage, magic: bytes = mcv3_tools.PAGE_MAGIC, number: int = NUMBER) -> numpy.ndarray:
    header: mcv3_tools.PageHeader = golden_header(golden)._replace(magic=magic, number=number)
    raw: numpy.ndarray = numpy.frombuffer(mcv3_tools.PAGE_HEADER.pack(*header) + golden.frame, numpy.uint8)
    bits: numpy.ndarray = numpy.unpackbits(raw, bitorder=mcv3_tools.BIT_ORDER)
    padding: int = -len(bits) % mcv3_tools.SYMBOL_BITS
    padded: numpy.ndarray = numpy.pad(bits, (0, padding))
    groups: numpy.ndarray = padded.reshape(-1, mcv3_tools.SYMBOL_BITS).astype(numpy.uint32)
    weights: numpy.ndarray = numpy.left_shift(1, numpy.arange(mcv3_tools.SYMBOL_BITS))
    return (groups * weights).sum(axis=1).astype(numpy.uint8)


def pages_file(frames: list[list[bytes]]) -> bytes:
    data: bytes = b""
    for pages in frames:
        data += struct.pack(COUNT_FORMAT, len(pages))
        for page in pages:
            data += struct.pack(COUNT_FORMAT, len(page)) + page

    return data


def sized_frame(width: int, height: int) -> bytes:
    return bytes(mcv3_tools.WIDTH_OFFSET) + struct.pack(DIMENSIONS_FORMAT, width, height)


def digest_of(colors: bytes) -> str:
    return hashlib.sha256(colors).hexdigest()


def report_of(digests: list[str]) -> str:
    return " ".join([STREAM, *digests]) + "\n"
