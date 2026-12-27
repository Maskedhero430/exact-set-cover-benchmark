"""Tests for main.py (Exact Set Cover Benchmark)."""

import io
import os
import random
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import main


def brute_force_set_cover(u: int, masks: list[int]) -> int:
    """Exhaustive exact minimum set cover for small instances."""
    full = (1 << u) - 1
    unique = list({m & full for m in masks if m & full})
    union = 0
    for m in unique:
        union |= m
    if union != full:
        return -1

    # Shortest-layer BFS over reachable covered masks guarantees exact minimum.
    seen = {0}
    frontier = [0]
    depth = 0
    while frontier:
        depth += 1
        nxt = []
        for cur in frontier:
            for m in unique:
                c = cur | m
                if c == full:
                    return depth
                if c not in seen:
                    seen.add(c)
                    nxt.append(c)
        frontier = nxt
    return -1


def run_cli(stdin_text: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "main.py"],
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )


class TestExactSetCover(unittest.TestCase):
    def test_sample(self) -> None:
        sample_in = (
            "2\n"
            "5 4\n"
            "3 0 1 2\n"
            "2 2 3\n"
            "2 3 4\n"
            "3 0 2 4\n"
            "4 3\n"
            "2 0 1\n"
            "2 1 2\n"
            "1 0\n"
        )
        proc = run_cli(sample_in)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, "2\n-1\n")

    def test_file_io(self) -> None:
        sample_in = (
            b"2\n"
            b"5 4\n"
            b"3 0 1 2\n"
            b"2 2 3\n"
            b"2 3 4\n"
            b"3 0 2 4\n"
            b"4 3\n"
            b"2 0 1\n"
            b"2 1 2\n"
            b"1 0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            in_dir = os.path.join(tmp, "input")
            out_dir = os.path.join(tmp, "output", "nested")
            os.makedirs(in_dir)

            # Single .in file (plus non-.in file and .in directory ignored) creates <id>.out.
            with open(os.path.join(in_dir, "case01.in"), "wb") as fh:
                fh.write(sample_in)
            with open(os.path.join(in_dir, "ignore.txt"), "wb") as fh:
                fh.write(b"ignored")
            os.makedirs(os.path.join(in_dir, "subdir.in"))

            main.main(input_dir=in_dir, output_dir=out_dir)
            out_path = os.path.join(out_dir, "case01.out")
            self.assertTrue(os.path.isfile(out_path))
            with open(out_path, "rb") as fh:
                self.assertEqual(fh.read(), b"2\n-1\n")

            # Multiple .in files raise ValueError.
            with open(os.path.join(in_dir, "case02.in"), "wb") as fh:
                fh.write(sample_in)
            with self.assertRaises(ValueError):
                main.main(input_dir=in_dir, output_dir=out_dir)

            # Empty input_dir falls back to stdin -> stdout.
            empty_dir = os.path.join(tmp, "empty_input")
            os.makedirs(empty_dir)
            fake_in = io.TextIOWrapper(io.BytesIO(sample_in))
            fake_out_buf = io.BytesIO()
            fake_out = io.TextIOWrapper(fake_out_buf)
            with mock.patch.object(sys, "stdin", fake_in), mock.patch.object(sys, "stdout", fake_out):
                main.main(input_dir=empty_dir, output_dir=out_dir)
            fake_out.flush()
            self.assertEqual(fake_out_buf.getvalue(), b"2\n-1\n")

    def test_file_io_env_and_umask(self) -> None:
        sample_in = (
            b"2\n"
            b"5 4\n"
            b"3 0 1 2\n"
            b"2 2 3\n"
            b"2 3 4\n"
            b"3 0 2 4\n"
            b"4 3\n"
            b"2 0 1\n"
            b"2 1 2\n"
            b"1 0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            in_dir = os.path.join(tmp, "in")
            out_dir = os.path.join(tmp, "out")
            os.makedirs(in_dir)
            with open(os.path.join(in_dir, "envcase.in"), "wb") as fh:
                fh.write(sample_in)

            # (a) Env-var override with no args to main.main().
            env = {"MAKEFUN_INPUT_DIR": in_dir, "MAKEFUN_OUTPUT_DIR": out_dir}
            with mock.patch.dict(os.environ, env, clear=False):
                main.main()
            out_path = os.path.join(out_dir, "envcase.out")
            self.assertTrue(os.path.isfile(out_path))
            with open(out_path, "rb") as fh:
                self.assertEqual(fh.read(), b"2\n-1\n")

            # (b) Output file mode must be 0o644 even under umask 0o077.
            out_umask_dir = os.path.join(tmp, "out_umask")
            old_umask = os.umask(0o077)
            try:
                main.main(input_dir=in_dir, output_dir=out_umask_dir)
            finally:
                os.umask(old_umask)
            umask_out_path = os.path.join(out_umask_dir, "envcase.out")
            self.assertEqual(os.stat(umask_out_path).st_mode & 0o777, 0o644)

    def test_edge_cases_cli(self) -> None:
        inp = "\r\n".join(
            [
                "",
                "   7   ",
                "",
                # 1: U=1 coverable
                "1 1",
                "1 0",
                # 2: U=1 empty subset only -> -1
                "1 1",
                "0",
                # 3: U=1 with empty + duplicates -> 1
                "1 3",
                "0",
                "1 0",
                "2 0 0",
                # 4: set covering everything among duplicates & empty sets -> 1
                "5 5",
                "0",
                "2 0 1",
                "5 0 1 2 3 4",
                "5 4 3 2 1 0",
                "3 1 2 3",
                # 5: duplicate subsets only, uncoverable element -> -1
                "4 3",
                "2 0 1",
                "2 1 0",
                "1 2",
                # 6: 3-cycle of pairs -> 2
                "3 3",
                "2 0 1",
                "2 1 2",
                "2 2 0",
                # 7: two disconnected triangles -> 2 + 2 = 4
                "6 6",
                "2 0 1",
                "2 1 2",
                "2 2 0",
                "2 3 4",
                "2 4 5",
                "2 5 3",
                "",
            ]
        )
        # Add extra internal spaces and tabs.
        inp = inp.replace(" ", " \t ")
        proc = run_cli(inp)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, "1\n-1\n1\n1\n-1\n2\n4\n")

    def test_known_structured_instances(self) -> None:
        # 5-cycle edge cover: 5 vertices, 5 edges -> ceil(5/2) = 3.
        c5 = [((1 << i) | (1 << ((i + 1) % 5))) for i in range(5)]
        self.assertEqual(main.solve_case(5, c5), 3)

        # 6-cycle edge cover: 6 vertices, 6 edges -> 3.
        c6 = [((1 << i) | (1 << ((i + 1) % 6))) for i in range(6)]
        self.assertEqual(main.solve_case(6, c6), 3)

        # Disjoint singleton forced cover for U=40.
        singletons = [1 << i for i in range(40)]
        self.assertEqual(main.solve_case(40, singletons), 40)

        # All-pairs + one full cover for U=40 -> 1.
        pairs = [(1 << i) | (1 << (i + 1)) for i in range(39)]
        pairs.append((1 << 40) - 1)
        self.assertEqual(main.solve_case(40, pairs), 1)

        # Element dominance reduction: element 0 and 1 always co-occur.
        masks = [
            0b0011 | 0b0100,
            0b0011 | 0b1000,
            0b0100 | 0b1000,
        ]
        self.assertEqual(main.solve_case(4, masks), 2)

        # Empty mask list -> -1.
        self.assertEqual(main.solve_case(3, []), -1)

    def test_memo_no_exclusion_branching(self) -> None:
        # Overlapping 4-sets requiring k >= 3 with symmetric/repeated remainders
        # so can(cur, k) exercises failed-memo reuse without sibling exclusion.
        u = 10
        masks = [
            0b0000001111,
            0b0000111100,
            0b0011110000,
            0b1111000000,
            0b1100000011,
            0b0000110011,
            0b0011001100,
            0b1100110000,
            0b0101010101,
            0b1010101010,
        ]
        # Verify exactness against exhaustive search and determinism across calls.
        expected = brute_force_set_cover(u, masks)
        self.assertEqual(expected, 2)
        self.assertEqual(main.solve_case(u, masks), expected)

        # Force k >= 3 optimal cover with multiple overlapping 3-sets (U=11, OPT=4).
        u2 = 11
        masks2 = [
            (1 << i) | (1 << ((i + 1) % u2)) | (1 << ((i + 3) % u2))
            for i in range(u2)
        ]
        expected2 = brute_force_set_cover(u2, masks2)
        self.assertGreaterEqual(expected2, 4)
        self.assertEqual(main.solve_case(u2, masks2), expected2)
        self.assertEqual(main.solve_case(u2, list(reversed(masks2))), expected2)

    def test_validation_errors(self) -> None:
        bad_inputs = [
            "",
            "0\n",
            "1\n0 1\n0\n",
            "1\n3 -1\n",
            "1\n3 1\n-1\n",
            "1\n3 1\n1 3\n",
            "1\n3 1\n1 -1\n",
            "1\n3 1\n2 0\n",
            "2\n2 1\n1 0\n",
        ]
        for bad in bad_inputs:
            with self.subTest(bad=bad):
                proc = run_cli(bad)
                self.assertNotEqual(proc.returncode, 0)

    def test_random_bruteforce_crosscheck(self) -> None:
        rng = random.Random(20261225)
        for trial in range(500):
            u = rng.randint(1, 12)
            m = rng.randint(1, 14)
            p = rng.uniform(0.12, 0.55)
            masks = []
            for _ in range(m):
                mask = 0
                for e in range(u):
                    if rng.random() < p:
                        mask |= 1 << e
                if rng.random() < 0.1:
                    mask = 0  # inject empty subsets
                masks.append(mask)
            if masks and rng.random() < 0.25:
                # Inject a duplicate subset.
                masks[rng.randrange(len(masks))] = masks[rng.randrange(len(masks))]

            expected = brute_force_set_cover(u, masks)
            actual = main.solve_case(u, masks)
            self.assertEqual(
                actual,
                expected,
                f"mismatch on trial={trial}, u={u}, masks={masks}",
            )

    def test_exact_cover_random_sparse_crosscheck(self) -> None:
        rng = random.Random(42)
        for trial in range(200):
            u = rng.randint(4, 14)
            m = rng.randint(6, 20)
            masks = []
            for _ in range(m):
                k = rng.randint(0, min(4, u))
                mask = 0
                for e in rng.sample(range(u), k):
                    mask |= 1 << e
                masks.append(mask)
            expected = brute_force_set_cover(u, masks)
            actual = main.solve_case(u, masks)
            self.assertEqual(
                actual,
                expected,
                f"mismatch on sparse trial={trial}, u={u}, masks={masks}",
            )


if __name__ == "__main__":
    unittest.main()
