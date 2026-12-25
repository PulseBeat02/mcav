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

import hashlib
import json
import random
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import mcv2_reference
import mcv2_tools
from mcv2_reference import Node, pack_frame
from mcv2_tools import archive_bytes as archive

PLACEHOLDER: str = 'unused'

SEED: int = 42

ARCHIVE_NAME: str = 'tree-0000'
ARCHIVE_PATH: str = f'archives/{ARCHIVE_NAME}.mcs'
SECOND_ARCHIVE_NAME: str = 'tree-0001'
ARCHIVES_FOLDER: str = 'archives'
FOLDER: str = 'out'
SPACED_FOLDER: str = 'out folder'
SUMMARY_NAME: str = 'summary.json'
CORPUS_NAME: str = 'test.mcs'

TOOLS_CLASS: str = 'me.brandonli.mcav.bukkit.media.mcv2.Mcv2Tools'

TOKEN_SEPARATOR: str = ' '

BUILD_ARCHIVES: str = 'differential_build_archives'
RUN_FUNCTION: str = 'run'

DIGEST_DIGITS: int = 64
REFERENCE_DIGEST: str = '0' * DIGEST_DIGITS
OTHER_DIGEST: str = 'f' * DIGEST_DIGITS

UNSUPPORTED: str = 'unsupported'
REJECT: str = 'reject'

FRAME: bytes = b'frame'
FIRST_RECORD: bytes = b'\1\2\3'
FOREIGN_FRAME: bytes = b'MCV1'

COUNTS_KEY: str = 'counts'
DISAGREEMENTS_KEY: str = 'disagreements'
DECODED_KEY: str = 'decoded'
FRAMES_KEY: str = 'frames'


class DifferentialTest(unittest.TestCase):
    def test_should_not_exempt_supported_frames_as_unsupported(self) -> None:
        status: int
        result: Any
        status, result = self.report([FRAME], [UNSUPPORTED])
        self.assertEqual(1, status)

        counts: Any = result[COUNTS_KEY]
        disagreements: Any = counts[DISAGREEMENTS_KEY]
        self.assertEqual(1, disagreements)

        self.assertNotIn('unsupported_skipped', counts)

        decoded: Any = counts[DECODED_KEY]
        self.assertEqual(0, decoded)

    def test_should_compare_a_supported_control(self) -> None:
        status: int
        result: Any
        status, result = self.report([FRAME], [REFERENCE_DIGEST])
        self.assertEqual(0, status)

        decoded: Any = result[COUNTS_KEY][DECODED_KEY]
        self.assertEqual(1, decoded)

    def test_should_compare_every_frame_after_a_disagreement(self) -> None:
        status: int
        result: Any
        status, result = self.report([b'one', b'two', b'three'], [UNSUPPORTED, REJECT, REFERENCE_DIGEST])
        self.assertEqual(1, status)

        counts: Any = result[COUNTS_KEY]
        frames: Any = counts[FRAMES_KEY]
        self.assertEqual(3, frames)

        disagreements: Any = counts[DISAGREEMENTS_KEY]
        self.assertEqual(2, disagreements)

        decoded: Any = counts[DECODED_KEY]
        self.assertEqual(1, decoded)

        disagreeing_frames: list[Any] = [entry['frame'] for entry in result[DISAGREEMENTS_KEY]]
        self.assertEqual([0, 1], disagreeing_frames)

    def test_should_count_rejections_pixels_and_missing_and_extra_results(self) -> None:
        expected: dict[str, list[str]] = {'same': [REJECT, 'a' * DIGEST_DIGITS, 'b' * DIGEST_DIGITS], 'missing': [REJECT]}
        actual: dict[str, list[str]] = {'same': [REJECT, 'a' * DIGEST_DIGITS, 'c' * DIGEST_DIGITS], 'extra': [REJECT]}
        counts: dict[str, int]
        failures: list[dict[str, object]]
        counts, failures = mcv2_tools.differential_compare(expected, actual)
        frames: int = counts[FRAMES_KEY]
        self.assertEqual(4, frames)

        decoded: int = counts[DECODED_KEY]
        self.assertEqual(1, decoded)

        refused: int = counts['refused']
        self.assertEqual(1, refused)

        disagreements: int = counts[DISAGREEMENTS_KEY]
        self.assertEqual(4, disagreements)

        reference: object = failures[0]['reference']
        self.assertEqual('b' * DIGEST_DIGITS, reference)

    def test_should_treat_only_a_value_error_of_the_reference_as_a_rejection(self) -> None:
        first: bytes = pack_frame(1, 1, 0, 0, {0: Node(mcv2_reference.SOLID, record=FIRST_RECORD)})
        skipped: bytes = pack_frame(1, 1, 2, 1, {})
        recovery: bytes = pack_frame(1, 1, 3, 3, {0: Node(mcv2_reference.SOLID, record=b'\4\5\6')})
        tokens: list[str] = mcv2_tools.differential_reference_tokens([first, FOREIGN_FRAME, skipped, recovery])
        self.assertEqual([hashlib.sha256(FIRST_RECORD).hexdigest(), REJECT, REJECT, hashlib.sha256(b'\4\5\6').hexdigest()], tokens)

        with patch.object(mcv2_tools.Decoder, 'accept', side_effect=RuntimeError('The decoder has a bug!')):
            with self.assertRaisesRegex(RuntimeError, 'bug'):
                mcv2_tools.differential_reference_tokens([first])

    def test_should_mutate_both_random_and_committed_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root: Path = Path(directory)
            original: bytes = pack_frame(1, 1, 0, 0, {0: Node(mcv2_reference.SOLID, record=FIRST_RECORD)})
            (root / CORPUS_NAME).write_bytes(archive([original]))
            arguments: SimpleNamespace = SimpleNamespace(seed=19, streams=2, conformance=2, mutants=2, corpus=root)
            chunks: dict[str, list[bytes]] = mcv2_tools.differential_build_archives(arguments)
            archive_count: int = len(chunks)
            self.assertEqual(12, archive_count)

            conformance: list[bytes] = chunks['conformance-0000-test']
            self.assertEqual([original], conformance)

            conformance_mutant: list[bytes] = chunks['conformance-0000-test-mutant-0']
            self.assertNotEqual([original], conformance_mutant)

            tree_mutant: list[bytes] = chunks['tree-0000-mutant-1']
            self.assertNotEqual(chunks[ARCHIVE_NAME], tree_mutant)

            rebuilt: dict[str, list[bytes]] = mcv2_tools.differential_build_archives(arguments)
            self.assertEqual(chunks, rebuilt)

    def test_should_truncate_and_change_bytes_when_mutating(self) -> None:
        original: list[bytes] = [b'abcdefgh', b'ijklmnop']
        mutations: list[list[bytes]] = [mcv2_tools.differential_mutant(original, random.Random(seed)) for seed in range(100)]
        truncated: bool = any(any(len(frame) < 8 for frame in chunks) for chunks in mutations)
        self.assertTrue(truncated)

        changed_in_place: bool = any(all(len(frame) == 8 for frame in chunks) for chunks in mutations)
        self.assertTrue(changed_in_place)

        all_changed: bool = all(chunks != original for chunks in mutations)
        self.assertTrue(all_changed)

        self.assertEqual([b'abcdefgh', b'ijklmnop'], original)

    def test_should_report_java_failures_as_findings(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            arguments: SimpleNamespace = SimpleNamespace(out=Path(directory), java=PLACEHOLDER, classpath=PLACEHOLDER, seed=SEED)
            with (
                patch.object(mcv2_tools, BUILD_ARCHIVES, return_value={ARCHIVE_NAME: [FOREIGN_FRAME]}),
                patch.object(mcv2_tools.subprocess, RUN_FUNCTION, return_value=SimpleNamespace(returncode=2, stderr='crash')),
                redirect_stderr(StringIO()),
            ):
                status: int = mcv2_tools.differential_run(arguments)
                self.assertEqual(2, status)

    def test_should_exit_2_and_print_java_errors_whatever_status_java_returns(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            arguments: SimpleNamespace = SimpleNamespace(
                out=Path(directory), java=PLACEHOLDER, classpath=PLACEHOLDER, seed=SEED
            )
            failure: SimpleNamespace = SimpleNamespace(returncode=1, stderr='crash')
            errors: StringIO = StringIO()
            with (
                patch.object(mcv2_tools, BUILD_ARCHIVES, return_value={ARCHIVE_NAME: [FOREIGN_FRAME]}),
                patch.object(mcv2_tools.subprocess, RUN_FUNCTION, return_value=failure),
                redirect_stderr(errors),
            ):
                status: int = mcv2_tools.differential_run(arguments)
            self.assertEqual(2, status)

            printed: str = errors.getvalue()
            self.assertIn('crash', printed)

    def test_should_report_a_java_result_with_more_frames_than_the_reference(self) -> None:
        expected: dict[str, list[str]] = {ARCHIVE_NAME: [REJECT]}
        actual: dict[str, list[str]] = {ARCHIVE_NAME: [REJECT, REJECT]}
        counts: dict[str, int]
        failures: list[dict[str, object]]
        counts, failures = mcv2_tools.differential_compare(expected, actual)
        frame_count: dict[str, object] = dict(archive=ARCHIVE_NAME, reason='frame count', mcav=2, reference=1)
        self.assertEqual([frame_count], failures)

        disagreements: int = counts[DISAGREEMENTS_KEY]
        self.assertEqual(1, disagreements)

    def test_should_flip_a_bit_when_the_mutations_cancel_out(self) -> None:
        randomizer: CancellingRandom = CancellingRandom()
        mutant: list[bytes] = mcv2_tools.differential_mutant([b'abcd'], randomizer)
        self.assertEqual([b'\x60bcd'], mutant)

    def test_should_refuse_negative_counts_and_runs_without_archives(self) -> None:
        refused: list[list[str]] = [
            ['--streams', '-1'],
            ['--conformance', '-1'],
            ['--mutants', '-1'],
            ['--streams', '0', '--conformance', '0'],
        ]
        status: object
        printed: str
        for options in refused:
            with self.subTest(options=options):
                status, printed = self.run_main(options)
                self.assertEqual(2, status)
                self.assertIn('at least one archive is required!', printed)

        status, printed = self.run_main(['--mutants', '0'])
        self.assertEqual(0, status)

    def run_main(self, options: list[str]) -> tuple[object, str]:
        errors: StringIO = StringIO()
        with (
            patch.object(mcv2_tools.sys, 'argv', [PLACEHOLDER, PLACEHOLDER, *options]),
            patch.object(mcv2_tools, 'differential_run', return_value=0),
            redirect_stderr(errors),
            self.assertRaises(SystemExit) as raised,
        ):
            mcv2_tools.differential_main()

        return raised.exception.code, errors.getvalue()

    def test_should_refuse_java_output_with_a_line_count_that_differs_from_the_archives(self) -> None:
        line: str = TOKEN_SEPARATOR.join(['{0}', REFERENCE_DIGEST])
        for lines in [[line, line], []]:
            with self.subTest(lines=len(lines)), self.assertRaisesRegex(ValueError, f'printed {len(lines)} lines for 1 archives!'):
                self.run_java_lines(FOLDER, {ARCHIVE_NAME: [FRAME]}, lines)

    def test_should_refuse_a_java_line_that_does_not_start_with_its_archive_path(self) -> None:
        wrong_paths: list[str] = [
            TOKEN_SEPARATOR.join(['elsewhere', REFERENCE_DIGEST]),
            f'{{0}}x{TOKEN_SEPARATOR}{REFERENCE_DIGEST}',
        ]
        for line in wrong_paths:
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, 'was expected!'):
                self.run_java_lines(FOLDER, {ARCHIVE_NAME: [FRAME]}, [line])

    def test_should_match_each_java_line_to_its_own_archive_when_the_folder_has_a_space(self) -> None:
        archives: dict[str, list[bytes]] = {ARCHIVE_NAME: [FRAME], SECOND_ARCHIVE_NAME: [FRAME]}
        lines: list[str] = [
            TOKEN_SEPARATOR.join(['{0}', REFERENCE_DIGEST]),
            TOKEN_SEPARATOR.join(['{1}', OTHER_DIGEST]),
        ]
        status: int = self.run_java_lines(SPACED_FOLDER, archives, lines, [[REFERENCE_DIGEST], [OTHER_DIGEST]])
        self.assertEqual(0, status)

    def run_java_lines(
        self,
        folder: str,
        archives: dict[str, list[bytes]],
        lines: list[str],
        reference_tokens: list[list[str]] | None = None,
    ) -> int:
        with tempfile.TemporaryDirectory() as directory:
            output: Path = Path(directory) / folder
            arguments: SimpleNamespace = SimpleNamespace(out=output, java=PLACEHOLDER, classpath=PLACEHOLDER, seed=SEED)
            paths: list[str] = [str(output / ARCHIVES_FOLDER / f'{name}.mcs') for name in archives]
            stdout: str = '\n'.join(line.format(*paths) for line in lines)
            response: SimpleNamespace = SimpleNamespace(returncode=0, stderr='', stdout=stdout)
            with (
                patch.object(mcv2_tools, BUILD_ARCHIVES, return_value=archives),
                patch.object(mcv2_tools, 'differential_reference_tokens', side_effect=reference_tokens or [[REFERENCE_DIGEST]]),
                patch.object(mcv2_tools.subprocess, RUN_FUNCTION, return_value=response),
                redirect_stdout(StringIO()),
            ):
                return mcv2_tools.differential_run(arguments)

    def test_should_refuse_an_empty_corpus_and_an_empty_conformance_archive(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            corpus: Path = Path(directory)
            arguments: SimpleNamespace = SimpleNamespace(
                seed=SEED, streams=0, conformance=1, mutants=0, corpus=corpus
            )
            with self.assertRaisesRegex(ValueError, 'has no committed conformance archives!'):
                mcv2_tools.differential_build_archives(arguments)

            (corpus / CORPUS_NAME).write_bytes(b'')
            with self.assertRaisesRegex(ValueError, 'is empty!'):
                mcv2_tools.differential_build_archives(arguments)

    def report(self, frames: list[bytes], tokens: list[str]) -> tuple[int, Any]:
        with tempfile.TemporaryDirectory() as directory:
            output: Path = Path(directory)
            arguments: SimpleNamespace = SimpleNamespace(out=output, java=PLACEHOLDER, classpath=PLACEHOLDER, seed=SEED)
            archive_path: str = str(output / ARCHIVE_PATH)
            response: SimpleNamespace = SimpleNamespace(
                returncode=0, stderr='', stdout=TOKEN_SEPARATOR.join([archive_path, *tokens])
            )
            with (
                patch.object(mcv2_tools, BUILD_ARCHIVES, return_value={ARCHIVE_NAME: frames}),
                patch.object(mcv2_tools, 'differential_reference_tokens', return_value=[REFERENCE_DIGEST] * len(frames)),
                patch.object(mcv2_tools.subprocess, RUN_FUNCTION, return_value=response) as launch,
                redirect_stdout(StringIO()),
            ):
                status: int = mcv2_tools.differential_run(arguments)

            command: Any = launch.call_args.args[0]
            self.assertEqual([PLACEHOLDER, '-cp', PLACEHOLDER, TOOLS_CLASS, 'digests', archive_path], command)

            return status, json.loads((output / SUMMARY_NAME).read_text())


class CancellingRandom(random.Random):

    def __init__(self) -> None:
        super().__init__()
        self.integers: list[int] = [2, 7, 7]

    def random(self) -> float:
        return 1.0

    def randint(self, a: int, b: int) -> int:
        return self.integers.pop(0)

    def choice(self, seq: Any) -> Any:
        return seq[0]

    def randrange(self, *arguments: int) -> int:
        return 0


if __name__ == '__main__':
    unittest.main()
