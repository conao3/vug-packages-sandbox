import importlib.util
import io
import os
import socketserver
import subprocess
import threading
import unittest
from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
from http.client import BadStatusLine, IncompleteRead
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock
from urllib.error import HTTPError, URLError

SCRIPT = Path(__file__).resolve().parents[1] / "nix-outputs.py"
SPEC = importlib.util.spec_from_file_location("nix_outputs", SCRIPT)
nix_outputs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(nix_outputs)

REV = "2786a2a72088ecf32aea5b3ec52099e6a7cff78f"
STORE = "/nix/store/" + "a" * 32 + "-hello"
HELLO_1 = "packages/he/hello/versions/1.star"
HELLO_2 = "packages/he/hello/versions/2.star"
FLAC = "packages/fl/flac/versions/1.star"


def record(kind="nix-output", **build):
    return {
        "build": {
            "kind": kind,
            "nix_system": "x86_64-linux",
            "nixpkgs_rev": REV,
            "nix_attribute": ["hello"],
            "outputs": ["out"],
            **build,
        }
    }


class ChangedTest(unittest.TestCase):
    def select(self, files, records=(HELLO_1, HELLO_2, FLAC)):
        def git(*args):
            return subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=test",
                    "-c",
                    "user.email=test@example.invalid",
                    "-c",
                    "commit.gpgsign=false",
                    *args,
                ],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()

        previous = os.getcwd()
        with TemporaryDirectory() as directory:
            os.chdir(directory)
            try:
                git("init", "-q")
                for path in {*files, HELLO_1, "packages/he/hello/old.star"}:
                    Path(path).parent.mkdir(parents=True, exist_ok=True)
                    Path(path).write_text("before\n")
                git("add", ".")
                git("commit", "-qm", "base")
                base = git("rev-parse", "HEAD")
                for path, text in files.items():
                    if text is None:
                        Path(path).unlink()
                    else:
                        Path(path).write_text(text)
                git("add", "-A")
                git("commit", "-qm", "head")
                args = Namespace(base=base, head="HEAD")
                return set(nix_outputs.changed(args, {p: record() for p in records}))
            finally:
                os.chdir(previous)

    def test_version_change_selects_that_version(self):
        self.assertEqual(self.select({HELLO_1: "after\n"}), {HELLO_1})

    def test_library_change_selects_every_record(self):
        self.assertEqual(
            self.select({"lib/records.star": "after\n"}), {HELLO_1, HELLO_2, FLAC}
        )

    def test_package_module_change_selects_every_version_of_the_package(self):
        self.assertEqual(
            self.select({"packages/he/hello/common.star": "after\n"}),
            {HELLO_1, HELLO_2},
        )

    def test_package_module_deletion_selects_every_version_of_the_package(self):
        self.assertEqual(
            self.select({"packages/he/hello/old.star": None}), {HELLO_1, HELLO_2}
        )

    def test_version_deletion_selects_nothing(self):
        self.assertEqual(self.select({HELLO_2: None}, (HELLO_1, FLAC)), set())

    def test_documentation_change_selects_nothing(self):
        self.assertEqual(self.select({"docs/records.md": "after\n"}), set())


class EvaluatedTest(unittest.TestCase):
    def evaluate(self, stdout, stderr="", returncode=0):
        result = subprocess.CompletedProcess([], returncode, stdout, stderr)
        with mock.patch.object(nix_outputs.subprocess, "run", return_value=result):
            return nix_outputs.evaluated(".")

    def test_missing_report_shows_stderr(self):
        with self.assertRaisesRegex(ValueError, "exited with 2 .*unknown option"):
            self.evaluate("", "error: unknown option\n", 2)

    def test_reported_errors_are_raised(self):
        with self.assertRaisesRegex(ValueError, "bad record"):
            self.evaluate('{"Errors": ["bad record"]}', returncode=254)

    def test_only_version_records_are_returned(self):
        report = '{"Errors": [], "Records": {"packages/he/hello/package.star": {}, "%s": {}}}'
        self.assertEqual(self.evaluate(report % HELLO_1), {HELLO_1: {}})


class StorePathsTest(unittest.TestCase):
    def test_invalid_input_never_reaches_nix(self):
        for build in (
            {"nix_attribute": ["a.b"]},
            {"nix_attribute": ["${x}"]},
            {"outputs": ["Out"]},
            {"nixpkgs_rev": "master"},
        ):
            with (
                self.subTest(build),
                mock.patch.object(nix_outputs, "run") as run,
                self.assertRaises(ValueError),
            ):
                nix_outputs.store_paths({HELLO_1: record(**build)})
            run.assert_not_called()


class FetchTest(unittest.TestCase):
    def fetch(self, *outcomes):
        opener = mock.Mock()
        opener.open.side_effect = outcomes
        with (
            mock.patch.object(nix_outputs, "build_opener", return_value=opener),
            mock.patch.object(nix_outputs.time, "sleep"),
        ):
            try:
                return nix_outputs.fetch_narinfo(STORE), opener.open.call_count
            except OSError as error:
                self.assertEqual(error.__notes__, [STORE])
                return error, opener.open.call_count

    def http_error(self, code):
        error = HTTPError("https://cache.nixos.org", code, "error", {}, None)
        self.addCleanup(error.close)
        return error

    def test_transient_failures_are_retried(self):
        for error in (self.http_error(503), URLError("reset"), TimeoutError()):
            with self.subTest(error):
                response = io.BytesIO(b"narinfo")
                response.length = None
                data = self.fetch(error, response)
                self.assertEqual(data, (b"narinfo", 2))

    def test_missing_path_is_not_retried(self):
        error, calls = self.fetch(self.http_error(404))
        self.assertEqual((error.code, calls), (404, 1))

    def test_attempts_are_bounded(self):
        _, calls = self.fetch(*[TimeoutError()] * 5)
        self.assertEqual(calls, nix_outputs.ATTEMPTS)


class BrokenResponseTest(unittest.TestCase):
    def serve(self, *responses):
        pending = list(responses)

        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                while self.rfile.readline().strip():
                    pass
                self.wfile.write(pending.pop(0))

        server = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        for patch in (
            mock.patch.object(
                nix_outputs, "CACHE", f"http://127.0.0.1:{server.server_address[1]}"
            ),
            mock.patch.dict(os.environ, {"no_proxy": "*"}),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        sleep = mock.patch.object(nix_outputs.time, "sleep")
        self.addCleanup(sleep.stop)
        return sleep.start(), pending

    BROKEN = (
        (b"HTTP/1.1 200 OK\r\nContent-Length: 9\r\n\r\nshort", IncompleteRead),
        (
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n9\r\nshort",
            IncompleteRead,
        ),
        (b"garbage\r\n\r\n", BadStatusLine),
    )

    def test_broken_response_is_retried(self):
        good = b"HTTP/1.1 200 OK\r\nContent-Length: 7\r\n\r\nnarinfo"
        for broken, _ in self.BROKEN:
            with self.subTest(broken):
                sleep, _ = self.serve(broken, good)
                self.assertEqual(nix_outputs.fetch_narinfo(STORE), b"narinfo")
                self.assertEqual(sleep.mock_calls, [mock.call(1)])

    def test_broken_responses_are_bounded(self):
        for broken, expected in self.BROKEN:
            with self.subTest(broken):
                sleep, pending = self.serve(*[broken] * (nix_outputs.ATTEMPTS + 1))
                with self.assertRaises(expected) as raised:
                    nix_outputs.fetch_narinfo(STORE)
                self.assertEqual(raised.exception.__notes__, [STORE])
                self.assertEqual(sleep.mock_calls, [mock.call(1), mock.call(2)])
                self.assertEqual(len(pending), 1)

    def test_oversized_body_is_cut_without_retry(self):
        size = 70000
        head = f"HTTP/1.1 200 OK\r\nContent-Length: {size}\r\n\r\n".encode()
        sleep, _ = self.serve(head + b"a" * size)
        self.assertEqual(len(nix_outputs.fetch_narinfo(STORE)), 65537)
        sleep.assert_not_called()


class CheckClosureTest(unittest.TestCase):
    def check(self, records, cache):
        stdout, stderr = io.StringIO(), io.StringIO()
        paths = {path: {"out": STORE} for path in records}
        with (
            mock.patch.object(nix_outputs, "evaluated", return_value=records),
            mock.patch.object(nix_outputs, "changed", side_effect=lambda _, r: r),
            mock.patch.object(
                nix_outputs,
                "store_paths",
                side_effect=lambda r: {path: paths[path] for path in r},
            ),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            status = nix_outputs.check_closure(Namespace(), cache)
        return status, stdout.getvalue(), stderr.getvalue()

    def test_summary_excludes_failures(self):
        cache = mock.Mock()
        cache.closure.side_effect = [{STORE}, ValueError("missing signature")]
        status, stdout, stderr = self.check(
            {HELLO_1: record(), HELLO_2: record()}, cache
        )
        self.assertEqual(status, 254)
        self.assertIn("Verified 1 of 2 Nix output records", stdout)
        self.assertIn(f"{HELLO_2}: missing signature", stderr)

    def test_broken_response_fails_only_its_record(self):
        cache = mock.Mock()
        cache.closure.side_effect = [IncompleteRead(b"short", 4), {STORE}]
        status, stdout, stderr = self.check(
            {HELLO_1: record(), HELLO_2: record()}, cache
        )
        self.assertEqual(status, 254)
        self.assertIn("Verified 1 of 2 Nix output records", stdout)
        self.assertIn(f"{HELLO_1}: IncompleteRead", stderr)

    def test_overlay_is_reported_as_skipped(self):
        cache = mock.Mock()
        cache.closure.return_value = {STORE}
        status, stdout, stderr = self.check(
            {HELLO_1: record(), FLAC: record("overlay")}, cache
        )
        self.assertEqual(status, 0)
        self.assertIn("Verified 1 of 1 Nix output records", stdout)
        self.assertIn(f"{FLAC}: skipped, overlay record", stderr)


class MainTest(unittest.TestCase):
    def test_broken_response_exits_without_traceback(self):
        error = IncompleteRead(b"short", 4)
        error.add_note(STORE)
        stderr = io.StringIO()
        with (
            mock.patch.object(nix_outputs, "measure", side_effect=error),
            mock.patch.object(
                nix_outputs.sys, "argv", ["nix-outputs.py", "record", "measure"]
            ),
            redirect_stderr(stderr),
        ):
            self.assertEqual(nix_outputs.main(), 254)
        self.assertIn(STORE, stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
