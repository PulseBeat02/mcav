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

import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from typing import Any
from unittest.mock import patch

import mcv2_tools

PROGRAM: str = "rate_quality"
CURVE_FILE: str = "curve.json"

OPTIONS: list[str] = ["--classpath", "lib", mcv2_tools.SOURCE_OPTION, "clip.rgb", "--lambdas", "0.5,2", mcv2_tools.FFMPEG_OPTION, "ffmpeg"]
ENCODER_ARGUMENT: str = "profile=DEFAULT"

BENCHMARK_POINT: dict[str, Any] = {"map_mbps": 1.5}
BENCHMARK_OUTPUT: str = f"Benchmark log.\n{json.dumps(BENCHMARK_POINT)}\n"

JAVA_STUB: str = "java-stub.sh"
JAVA_STUB_MARKER: str = "benchmark-failed-marker"
JAVA_STUB_SCRIPT: str = f"#!/bin/sh\necho {JAVA_STUB_MARKER} >&2\nexit 1\n"
JAVA_STUB_MODE: int = 0o755

VMAF_MEAN: float = 90.0
VMAF_MINIMUM: float = 80.0


class RateQualityTest(unittest.TestCase):

    def test_should_run_the_benchmark_once_per_lambda(self) -> None:
        commands: list[Any]
        _: Any
        commands, _ = self.run_rate_quality()
        self.assertEqual(2, len(commands))
        for command, value in zip(commands, ["0.5", "2"]):
            with self.subTest(value=value):
                self.assertIn(mcv2_tools.BENCHMARK_COMMAND, command)
                self.assertIn(f"lambda={value}", command)
                self.assertEqual(ENCODER_ARGUMENT, command[-1])

    def test_should_write_one_scored_point_per_lambda(self) -> None:
        _: list[Any]
        curve: Any
        _, curve = self.run_rate_quality()
        scores: dict[str, Any] = {mcv2_tools.VMAF_MEAN_KEY: VMAF_MEAN, mcv2_tools.VMAF_MINIMUM_KEY: VMAF_MINIMUM}
        point: dict[str, Any] = {**BENCHMARK_POINT, "encoder": ENCODER_ARGUMENT, **scores}
        expected: list[dict[str, Any]] = [{**point, "lambda": 0.5}, {**point, "lambda": 2.0}]
        self.assertEqual(expected, curve)

    def test_should_show_the_standard_error_of_a_failed_benchmark(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root: Path = Path(directory)
            java: Path = root / JAVA_STUB
            java.write_text(JAVA_STUB_SCRIPT)
            java.chmod(JAVA_STUB_MODE)
            command: list[str] = [
                sys.executable,
                mcv2_tools.__file__,
                PROGRAM,
                *OPTIONS,
                mcv2_tools.JAVA_OPTION,
                str(java),
                mcv2_tools.OUTPUT_OPTION,
                str(root / CURVE_FILE),
            ]
            result: subprocess.CompletedProcess[str] = subprocess.run(command, capture_output=True, text=True)

        self.assertEqual(1, result.returncode)
        self.assertIn(JAVA_STUB_MARKER, result.stderr)

    def test_should_accept_exactly_the_requested_number_of_scores(self) -> None:
        graphs: list[str]
        result: tuple[Any, Any]
        graphs, result = self.score([100.0, 50.0, 90.0], 3)
        self.assertEqual((80.0, 50.0), result)
        self.assertIn("shortest=1", graphs[0])

    def test_should_refuse_more_or_fewer_scores_than_frames(self) -> None:
        for scores in [[100.0] * 4, [100.0] * 2]:
            with self.subTest(scores=len(scores)), self.assertRaisesRegex(RuntimeError, f"Got {len(scores)} libvmaf scores for 3 frames!"):
                self.score(scores, 3)

    def score(self, scores: list[float], frames: int) -> tuple[list[str], tuple[Any, Any]]:
        graphs: list[str] = []

        def write_log(command: list[str], **_: Any) -> None:
            graph: str = command[command.index(mcv2_tools.FILTER_GRAPH_FLAG) + 1]
            graphs.append(graph)
            log: str = graph.split("log_path=")[1]
            entries: list[dict[str, Any]] = [
                {mcv2_tools.VMAF_METRICS_KEY: {mcv2_tools.VMAF_SCORE_KEY: score}} for score in scores
            ]
            Path(log).write_text(json.dumps({mcv2_tools.VMAF_FRAMES_KEY: entries}))

        with patch.object(subprocess, "run", side_effect=write_log):
            result: tuple[Any, Any] = mcv2_tools.rate_quality_vmaf("ffmpeg", "source.rgb", "decoded.rgb", 8, 8, frames, 5.0)

        return graphs, result

    def run_rate_quality(self) -> tuple[list[Any], Any]:
        benchmark: subprocess.CompletedProcess[str] = subprocess.CompletedProcess([], 0, stdout=BENCHMARK_OUTPUT, stderr="")
        with tempfile.TemporaryDirectory() as directory:
            out_path: Path = Path(directory) / CURVE_FILE
            arguments: list[str] = [PROGRAM, *OPTIONS, mcv2_tools.OUTPUT_OPTION, str(out_path), "--", ENCODER_ARGUMENT]
            with (
                patch.object(sys, "argv", arguments),
                patch.object(subprocess, "run", return_value=benchmark) as run,
                patch.object(mcv2_tools, "rate_quality_vmaf", return_value=(VMAF_MEAN, VMAF_MINIMUM)),
                redirect_stderr(StringIO()),
            ):
                mcv2_tools.rate_quality_main()

            curve: Any = json.loads(out_path.read_text())

        commands: list[Any] = [call.args[0] for call in run.call_args_list]
        return commands, curve


if __name__ == "__main__":
    unittest.main()
