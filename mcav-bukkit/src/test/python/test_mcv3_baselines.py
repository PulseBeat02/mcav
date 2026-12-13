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
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import copy
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import mcv3_baselines as baselines

TEST_FORMAT = {"width": 2, "height": 2, "fps": 30, "frames": 3}


class BaselineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.source = self.directory / "raw source.rgb"
        self.source.write_bytes(bytes(range(36)))
        self.manifest = self.directory / "manifest.json"
        self.output = self.directory / "cache"
        self.entry = {"id": "clip", "kind": "camera", "path": self.source.name, **TEST_FORMAT,
                      "sha256": baselines.sha256_file(self.source), "source": "owner", "license": "CC0-1.0"}
        self.write_manifest()
        self.addCleanup(patch.stopall)
        self.production_format = baselines.FORMAT
        patch.object(baselines, "FORMAT", TEST_FORMAT).start()
        self.version = "ffmpeg version test\nbuild configuration and library versions\n"
        self.failed_stage = None
        self.decoded_frames = TEST_FORMAT["frames"]
        self.scored_frames = TEST_FORMAT["frames"]
        self.subprocess = patch.object(baselines.subprocess, "run", side_effect=self.fake_subprocess).start()

    def write_manifest(self) -> None:
        self.manifest.write_text(json.dumps([self.entry]), encoding="utf-8")

    def invoke(self, *extra: str) -> tuple[int, str]:
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(StringIO()):
            status = baselines.main([str(self.manifest), "--ffmpeg", "/explicit/ffmpeg", "--output", str(self.output), *extra])
        return status, output.getvalue()

    def framehash(self) -> str:
        header = "#tb 0: 1/30\n#dimensions 0: 2x2\n"
        return header + "\n".join(f"0, {number}, {number}, 1, 6, abc" for number in range(self.decoded_frames))

    def score_document(self) -> dict:
        return {"frames": [{"frameNum": number, "metrics": {"vmaf": 90.0}} for number in range(self.scored_frames)],
                "pooled_metrics": {"vmaf": {"mean": 90.0}}}

    def fake_subprocess(self, command, **options):
        self.assertTrue(options["check"])
        self.assertTrue(options["capture_output"])
        self.assertTrue(options["text"])
        if command[-1] == "-version":
            return subprocess.CompletedProcess(command, 0, stdout=self.version)
        directory = options["cwd"]
        if "-c:v" in command and command[command.index("-c:v") + 1] != "rawvideo":
            stage = "encode"
            (directory / baselines.ARTIFACT).write_bytes(b"mock encoded container")
            text = ""
        elif "framehash" in command:
            stage = "decode"
            text = self.framehash()
        else:
            stage = "vmaf"
            (directory / baselines.VMAF_PENDING).write_text(json.dumps(self.score_document()), encoding="utf-8")
            text = ""
        if stage == self.failed_stage:
            raise subprocess.CalledProcessError(1, command, stderr="mock failure")
        return subprocess.CompletedProcess(command, 0, stdout=text)

    def identity(self) -> dict:
        entry = baselines.load_manifest(self.manifest)[0]
        codec, options, qualities = baselines.BASELINES[0]
        return {"schema": 1, "ffmpeg_version": self.version, "source": entry, "codec": codec, "crf": qualities[0],
                "commands": baselines.commands("/explicit/ffmpeg", entry, codec, options, qualities[0])}

    def test_production_format(self) -> None:
        self.assertEqual({"width": 1920, "height": 1080, "fps": 30, "frames": 120}, self.production_format)

    def test_valid_manifest_all_kinds(self) -> None:
        for kind in baselines.KINDS:
            self.entry["kind"] = kind
            self.write_manifest()
            loaded = baselines.load_manifest(self.manifest)[0]
            self.assertEqual(str(self.source.resolve()), loaded["path"])
        self.subprocess.assert_not_called()

    def test_strict_manifest_validation(self) -> None:
        invalid = [None, {}, [], [None], [self.entry, self.entry]]
        for field in self.entry:
            missing = dict(self.entry)
            del missing[field]
            invalid.append([missing])
        for field in baselines.FIELDS - TEST_FORMAT.keys():
            invalid.extend([[{**self.entry, field: value}] for value in (None, 1, "", "  ")])
        for field in TEST_FORMAT:
            invalid.extend([[{**self.entry, field: value}] for value in (True, 1, float(TEST_FORMAT[field]), str(TEST_FORMAT[field]))])
        invalid.extend([[{**self.entry, "extra": 1}], [{**self.entry, "kind": "other"}],
                        [{**self.entry, "sha256": "0" * 64}], [{**self.entry, "sha256": "Z" * 64}],
                        [{**self.entry, "path": "missing.rgb"}], [{**self.entry, "path": "."}]])
        for document in invalid:
            with self.subTest(document=document):
                self.manifest.write_text(json.dumps(document), encoding="utf-8")
                self.assertEqual(1, self.invoke()[0])
        self.subprocess.assert_not_called()

    def test_duplicate_json_keys(self) -> None:
        self.manifest.write_text('[{"id":"first","id":"second"}]', encoding="utf-8")
        self.assertEqual(1, self.invoke()[0])
        self.subprocess.assert_not_called()

    def test_raw_length_and_hash(self) -> None:
        for content in (b"", bytes(35), bytes(37), bytes(36)):
            with self.subTest(length=len(content)):
                self.source.write_bytes(content)
                self.assertEqual(1, self.invoke()[0])
        self.subprocess.assert_not_called()

    def test_required_explicit_options(self) -> None:
        for arguments in ([str(self.manifest)], [str(self.manifest), "--output", str(self.output)],
                          [str(self.manifest), "--ffmpeg", "/explicit/ffmpeg"]):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as failure:
                baselines.main(arguments)
            self.assertEqual(2, failure.exception.code)
        self.subprocess.assert_not_called()

    def test_plan_never_runs_ffmpeg_or_creates_output(self) -> None:
        status, text = self.invoke("--plan")
        self.assertEqual(0, status)
        self.assertEqual(12, len(json.loads(text)["jobs"]))
        self.subprocess.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_relative_ffmpeg_path_remains_valid_in_cache_directory(self) -> None:
        with patch.object(baselines.shutil, "which", return_value=None):
            output = StringIO()
            with redirect_stdout(output):
                status = baselines.main([str(self.manifest), "--ffmpeg", "./tools/ffmpeg",
                                         "--output", str(self.output), "--plan"])
        self.assertEqual(0, status)
        executable = str(Path("tools/ffmpeg").resolve())
        for job in json.loads(output.getvalue())["jobs"]:
            for command in job["commands"].values():
                self.assertEqual(executable, command[0])
        self.subprocess.assert_not_called()

    def test_failed_or_invalid_version_does_not_encode(self) -> None:
        self.version = "invalid version"
        self.assertEqual(1, self.invoke()[0])
        self.assertEqual(1, self.subprocess.call_count)
        self.assertFalse(self.output.exists())
        self.subprocess.reset_mock()
        self.subprocess.side_effect = subprocess.CalledProcessError(1, ["ffmpeg", "-version"])
        self.assertEqual(1, self.invoke()[0])
        self.assertEqual(1, self.subprocess.call_count)
        self.assertFalse(self.output.exists())

    def test_complete_codec_matrix_and_scoring_commands(self) -> None:
        jobs = json.loads(self.invoke("--plan")[1])["jobs"]
        self.assertEqual([18, 24, 30, 36, 20, 32, 44, 56, 20, 32, 44, 56], [job["crf"] for job in jobs])
        for job in jobs:
            encode = job["commands"]["encode"]
            score = job["commands"]["vmaf"]
            self.assertEqual("12", encode[encode.index("-threads") + 1])
            self.assertEqual("12", encode[-4])
            self.assertEqual("3", encode[encode.index("-frames:v") + 1])
            self.assertIn("rgb24", encode)
            self.assertEqual(2, score.count("-i"))
            self.assertEqual(str(self.source.resolve()), score[score.index("rawvideo") + 10])
            graph = score[score.index("-filter_complex") + 1]
            self.assertIn("[distorted][reference]libvmaf=n_threads=12", graph)
            self.assertIn("shortest=1:repeatlast=0:eof_action=endall", graph)
            self.assertEqual(2, graph.count("settb=1/30,setpts=N"))
        self.assertIn("veryslow", jobs[0]["commands"]["encode"])
        self.assertIn("good", jobs[4]["commands"]["encode"])
        self.assertIn("-cpu-used", jobs[4]["commands"]["encode"])
        self.assertIn("-b:v", jobs[4]["commands"]["encode"])
        self.assertIn("lp=12", jobs[8]["commands"]["encode"])

    def test_sequential_run_and_cache_reuse(self) -> None:
        status, text = self.invoke()
        self.assertEqual(0, status)
        results = json.loads(text)["results"]
        self.assertEqual(12, len(results))
        self.assertEqual(37, self.subprocess.call_count)
        for result in results:
            self.assertFalse(result["cache_hit"])
            self.assertEqual(0.1, result["duration_seconds"])
            self.assertEqual(len(b"mock encoded container") * 8 / 0.1, result["offline_proxy_bits_per_second"])
            self.assertIn("OFFLINE", result["rate_label"])
        calls = self.subprocess.call_args_list[1:]
        for offset in range(0, len(calls), 3):
            self.assertEqual(baselines.ARTIFACT, calls[offset].args[0][-1])
            self.assertIn("framehash", calls[offset + 1].args[0])
            self.assertIn("-filter_complex", calls[offset + 2].args[0])
        self.subprocess.reset_mock()
        status, text = self.invoke()
        self.assertEqual(0, status)
        self.assertTrue(all(result["cache_hit"] for result in json.loads(text)["results"]))
        self.assertEqual(1, self.subprocess.call_count)

    def test_source_options_and_exact_version_invalidate(self) -> None:
        original = self.identity()
        result = baselines.measure(original, self.output)
        changes = []
        changed = copy.deepcopy(original)
        changed["ffmpeg_version"] += "different build\n"
        changes.append(changed)
        for stage in ("encode", "decode", "vmaf"):
            changed = copy.deepcopy(original)
            changed["commands"][stage] += ["-changed-option", "1"]
            changes.append(changed)
        self.source.write_bytes(bytes(reversed(range(36))))
        self.entry["sha256"] = baselines.sha256_file(self.source)
        self.write_manifest()
        changes.append(self.identity())
        for identity in changes:
            with self.subTest(identity=identity):
                measured = baselines.measure(identity, self.output)
                self.assertFalse(measured["cache_hit"])
                self.assertNotEqual(result["cache_key"], measured["cache_key"])

    def test_failed_subprocess_never_cached_even_with_partial_outputs(self) -> None:
        for stage in ("encode", "decode", "vmaf"):
            with self.subTest(stage=stage):
                identity = self.identity()
                identity["test_case"] = stage
                self.failed_stage = stage
                for attempt in range(2):
                    with self.assertRaises(subprocess.CalledProcessError):
                        baselines.measure(identity, self.output)
                self.failed_stage = None
                self.assertFalse(baselines.measure(identity, self.output)["cache_hit"])
                self.assertTrue(baselines.measure(identity, self.output)["cache_hit"])

    def test_mismatched_frames_never_scored_or_cached(self) -> None:
        for count in (2, 4):
            self.decoded_frames = count
            with self.assertRaises(ValueError):
                baselines.measure(self.identity(), self.output)
            self.assertFalse(any(self.output.rglob(baselines.RECORD)))
        self.assertFalse(any("-filter_complex" in call.args[0] for call in self.subprocess.call_args_list))

    def test_decoded_dimensions_cadence_and_timestamps(self) -> None:
        entry = self.identity()["source"]
        for text in (self.framehash().replace("2x2", "4x2"), self.framehash().replace("1/30", "1/24"),
                     self.framehash().replace("0, 1, 1, 1", "0, 0, 0, 1")):
            with self.assertRaises(ValueError):
                baselines.validate_decoded(text, entry)

    def test_invalid_vmaf_never_cached(self) -> None:
        for count in (2, 4):
            self.scored_frames = count
            with self.assertRaises(ValueError):
                baselines.measure(self.identity(), self.output)
            self.assertFalse(any(self.output.rglob(baselines.RECORD)))

    def test_invalid_vmaf_values_and_sequence(self) -> None:
        path = self.directory / "invalid.json"
        for value in (float("nan"), float("inf"), -1, 101, True, "90"):
            document = self.score_document()
            document["pooled_metrics"]["vmaf"]["mean"] = value
            path.write_text(json.dumps(document), encoding="utf-8")
            with self.assertRaises(ValueError):
                baselines.vmaf_score(path, 3)
        document = self.score_document()
        document["frames"][1]["frameNum"] = 0
        path.write_text(json.dumps(document), encoding="utf-8")
        with self.assertRaises(ValueError):
            baselines.vmaf_score(path, 3)

    def test_missing_corrupt_or_modified_artifacts_force_rebuild(self) -> None:
        identity = self.identity()
        result = baselines.measure(identity, self.output)
        directory = self.output / result["cache_key"]
        for filename, content in ((baselines.ARTIFACT, b""), (baselines.ARTIFACT, b"x" * len(b"mock encoded container")),
                                  (baselines.VMAF_LOG, b"{}"), (baselines.RECORD, b"{"),
                                  (baselines.ARTIFACT, None), (baselines.VMAF_LOG, None)):
            with self.subTest(filename=filename, content=content):
                path = directory / filename
                if content is None:
                    path.unlink()
                else:
                    path.write_bytes(content)
                self.assertFalse(baselines.measure(identity, self.output)["cache_hit"])

    def test_atomic_json_preserves_previous_record_on_failure(self) -> None:
        path = self.directory / "atomic.json"
        baselines.atomic_json(path, {"old": True})
        before = set(self.directory.iterdir())
        with patch.object(baselines.os, "replace", side_effect=OSError("mock replace failure")), self.assertRaises(OSError):
            baselines.atomic_json(path, {"new": True})
        self.assertEqual({"old": True}, baselines.read_json(path))
        self.assertEqual(before, set(self.directory.iterdir()))

    def test_cli_reports_subprocess_failure(self) -> None:
        self.failed_stage = "vmaf"
        self.assertEqual(1, self.invoke()[0])
        self.assertFalse(any(self.output.rglob(baselines.RECORD)))


if __name__ == "__main__":
    unittest.main()
