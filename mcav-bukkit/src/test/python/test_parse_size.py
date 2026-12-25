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
import unittest
from contextlib import redirect_stderr
from io import StringIO

import mcv2_tools

SIZE_OPTION: str = "--size"

INVALID_SIZES: list[str] = ["1920", "1x2x3", "0x0", "0x5", "5x0", "-1x5", "5x-1", "axb", "", "x"]


class ParseSizeTest(unittest.TestCase):
    def test_should_return_the_width_and_height(self) -> None:
        size: tuple[int, int] = self.parse("1920x1080")
        self.assertEqual((1920, 1080), size)

    def test_should_exit_2_on_a_size_that_is_not_a_positive_width_and_height(self) -> None:
        for text in INVALID_SIZES:
            with self.subTest(text=text):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as ended:
                    self.parse(text)

                self.assertEqual(2, ended.exception.code)

    def parse(self, text: str) -> tuple[int, int]:
        parser: argparse.ArgumentParser = argparse.ArgumentParser()
        parser.add_argument(SIZE_OPTION, type=mcv2_tools.parse_size)
        arguments: argparse.Namespace = parser.parse_args([f"{SIZE_OPTION}={text}"])
        return arguments.size


if __name__ == "__main__":
    unittest.main()
