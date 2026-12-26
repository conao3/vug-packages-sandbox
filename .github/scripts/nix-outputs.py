import argparse
import base64
import json
import os
import re
import ssl
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from http.client import HTTPException, IncompleteRead
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, build_opener

CACHE = "https://cache.nixos.org"
KEY_NAME = "cache.nixos.org-1"
KEY = "6NCHdD59X431o0gWypbMrAURkbJ16ZPMQFGspcDShjY="  # gitleaks:allow
NIX32 = "0123456789abcdfghijklmnpqrsvwxyz"
STORE_PATH = re.compile(rf"/nix/store/[{NIX32}]{{32}}-[A-Za-z0-9+._?=-]+")
NAR_HASH = re.compile(rf"sha256:[01][{NIX32}]{{51}}")
ATTRIBUTE = re.compile(r"[A-Za-z0-9_+'-]+(?:\.[A-Za-z0-9_+'-]+)*")
OUTPUT = re.compile(r"[a-z0-9][a-z0-9+._-]{0,63}")
VERSION_RECORD = re.compile(r"packages/[^/]+/[^/]+/versions/[^/]+\.star")
ATTEMPTS = 3
TLS = ssl.create_default_context()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_narinfo(path):
    url = f"{CACHE}/{Path(path).name[:32]}.narinfo"
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with build_opener(NoRedirect(), HTTPSHandler(context=TLS)).open(
                url, timeout=30
            ) as response:
                data = response.read(65537)
                # read(amt) returns a truncated Content-Length body silently.
                if response.length and len(data) < 65537:
                    raise IncompleteRead(data, response.length)
                return data
        except (HTTPException, OSError) as error:
            permanent = (
                isinstance(error, HTTPError) and error.code < 500 and error.code != 429
            )
            if permanent or attempt == ATTEMPTS:
                error.add_note(path)
                raise
        time.sleep(2 ** (attempt - 1))


@lru_cache(maxsize=16384)
def narinfo(path):
    if not STORE_PATH.fullmatch(path):
        raise ValueError(f"invalid Nix store path: {path}")
    data = fetch_narinfo(path)
    if len(data) > 65536:
        raise ValueError(f"{path}: oversized narinfo")
    fields = {}
    signatures = []
    for line in data.decode("ascii").splitlines():
        name, value = line.split(": ", 1)
        if name == "Sig":
            if value.startswith(f"{KEY_NAME}:"):
                signatures.append(value.split(":", 1)[1])
        elif name in fields:
            raise ValueError(f"{path}: repeated {name}")
        else:
            fields[name] = value

    nar_hash = fields.get("NarHash", "")
    size = fields.get("NarSize", "")
    if (
        fields.get("StorePath") != path
        or not NAR_HASH.fullmatch(nar_hash)
        or not re.fullmatch(r"[1-9][0-9]*", size)
    ):
        raise ValueError(f"{path}: invalid StorePath, NarHash or NarSize")
    references = [f"/nix/store/{name}" for name in fields.get("References", "").split()]
    if any(not STORE_PATH.fullmatch(ref) for ref in references) or len(
        references
    ) != len(set(references)):
        raise ValueError(f"{path}: invalid References")
    fingerprint = f"1;{path};{nar_hash};{size};{','.join(sorted(references))}"
    file_size = int(fields.get("FileSize", "0"))
    return nar_hash, references, fingerprint, signatures, file_size, int(size)


class Cache:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.public_key = self.directory / "public.der"
        self.public_key.write_bytes(
            bytes.fromhex("302a300506032b6570032100") + base64.b64decode(KEY)
        )
        self.verified = {}

    def verify(self, path):
        if path in self.verified:
            return self.verified[path]
        nar_hash, references, fingerprint, signatures, _, _ = narinfo(path)
        message_file = self.directory / "message"
        signature_file = self.directory / "signature"
        message_file.write_text(fingerprint, encoding="ascii")
        for signature in signatures:
            try:
                signature_file.write_bytes(base64.b64decode(signature, validate=True))
            except ValueError:
                continue
            result = subprocess.run(
                [
                    "openssl",
                    "pkeyutl",
                    "-verify",
                    "-rawin",
                    "-pubin",
                    "-keyform",
                    "DER",
                    "-inkey",
                    self.public_key,
                    "-in",
                    message_file,
                    "-sigfile",
                    signature_file,
                ],
                capture_output=True,
                check=False,
            )
            if result.returncode == 0:
                self.verified[path] = nar_hash, references
                return self.verified[path]
        raise ValueError(f"{path}: missing valid {KEY_NAME} signature")

    def closure(self, paths):
        pending = set(paths)
        visited = set()
        with ThreadPoolExecutor(max_workers=12) as executor:
            while pending:
                if len(visited) + len(pending) > 16384:
                    raise ValueError("Nix reference closure exceeds 16384 paths")
                list(executor.map(narinfo, sorted(pending - self.verified.keys())))
                visited.update(pending)
                pending = {
                    ref for path in pending for ref in self.verify(path)[1]
                } - visited
        return visited


def run(*command):
    return subprocess.check_output(command, text=True)


def evaluated(root):
    vug = os.environ.get("VUG", "vug")
    result = subprocess.run(
        [vug, "record", "check-tree", "--root", root, "--evaluated"],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"{vug} exited with {result.returncode} without a JSON report: "
            f"{result.stderr.strip()}"
        ) from error
    if result.returncode != 0 or report["Errors"]:
        raise ValueError("\n".join(report["Errors"]) or result.stderr)
    return {
        path: record
        for path, record in report["Records"].items()
        if VERSION_RECORD.fullmatch(path)
    }


def nix_outputs(records):
    """Select the records that cache.nixos.org serves; overlays are not there."""
    selected = {
        path: record
        for path, record in records.items()
        if record["build"]["kind"] == "nix-output"
    }
    for path in sorted(records.keys() - selected.keys()):
        kind = records[path]["build"]["kind"]
        print(f"{path}: skipped, {kind} record", file=sys.stderr)
    return selected


def nix_string(value):
    return json.dumps(value).replace("${", "\\${")


def store_paths(records, revision=None):
    groups = {}
    for path, record in records.items():
        build = record["build"]
        for name in build["nix_attribute"]:
            if not ATTRIBUTE.fullmatch(name) or "." in name:
                raise ValueError(f"{path}: invalid attribute component {name}")
        for output in build["outputs"]:
            if not OUTPUT.fullmatch(output):
                raise ValueError(f"{path}: invalid output {output}")
        key = revision or build["nixpkgs_rev"], build["nix_system"]
        if not re.fullmatch(r"[0-9a-f]{40}", key[0]):
            raise ValueError(f"{path}: nixpkgs_rev must be a commit")
        groups.setdefault(key, {})[path] = build
    result = {}
    for (rev, system), builds in sorted(groups.items()):
        fields = []
        for path, build in sorted(builds.items()):
            attribute = ".".join(nix_string(name) for name in build["nix_attribute"])
            outputs = " ".join(
                f"{nix_string(output)} = p.{attribute}.{nix_string(output)}.outPath;"
                for output in build["outputs"]
            )
            fields.append(f"{nix_string(path)} = {{ {outputs} }};")
        expression = (
            f"let p = (builtins.getFlake {nix_string(f'github:NixOS/nixpkgs/{rev}')})"
            f".legacyPackages.{nix_string(system)}; in {{ {' '.join(fields)} }}"
        )
        result.update(
            json.loads(
                run(
                    "nix",
                    "eval",
                    "--json",
                    "--impure",
                    "--extra-experimental-features",
                    "nix-command flakes",
                    "--expr",
                    expression,
                )
            )
        )
    return result


def changed(args, records):
    base = run(
        "git", "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}"
    ).strip()
    head = run(
        "git", "rev-parse", "--verify", "--end-of-options", f"{args.head}^{{commit}}"
    ).strip()
    files = run(
        "git", "diff", "--name-only", "--no-renames", "-z", base, head, "--"
    ).split("\0")
    if any(path.startswith("lib/") for path in files):
        return records
    # Versions may load any other module of their own package.
    packages = {
        tuple(path.split("/")[:3])
        for path in files
        if path.startswith("packages/") and not VERSION_RECORD.fullmatch(path)
    }
    return {
        path: record
        for path, record in records.items()
        if path in files or tuple(path.split("/")[:3]) in packages
    }


def check_closure(args, cache):
    records = nix_outputs(changed(args, evaluated(".")))
    failed = 0
    for path, outputs in sorted(store_paths(records).items()):
        try:
            for output in outputs.values():
                if not STORE_PATH.fullmatch(output):
                    raise ValueError(f"invalid store path {output}")
            print(f"{path}: {len(cache.closure(outputs.values()))} signed cache paths")
        except (HTTPException, OSError, ValueError) as error:
            print(f"{path}: {error}", *getattr(error, "__notes__", []), file=sys.stderr)
            failed += 1
    print(f"Verified {len(records) - failed} of {len(records)} Nix output records")
    return 254 if failed else 0


def measure(args, cache):
    records = nix_outputs(evaluated("."))
    generations = []
    union = set()
    for revision in args.nixpkgs_rev or ["records"]:
        revision = None if revision == "records" else revision
        roots = [
            output
            for outputs in store_paths(records, revision).values()
            for output in outputs.values()
        ]
        paths = cache.closure(roots)
        union |= paths
        generations.append(
            {
                "nixpkgs_rev": revision or "records",
                "roots": len(roots),
                "paths": len(paths),
                "file_size": sum(narinfo(path)[4] for path in paths),
                "nar_size": sum(narinfo(path)[5] for path in paths),
            }
        )
    print(
        json.dumps(
            {
                "records": len(records),
                "generations": generations,
                "union": {
                    "paths": len(union),
                    "file_size": sum(narinfo(path)[4] for path in union),
                    "nar_size": sum(narinfo(path)[5] for path in union),
                },
            },
            indent=2,
        )
    )
    return 0


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_subparsers(required=True).add_parser("record")
    operations = group.add_subparsers(required=True)
    check = operations.add_parser(
        "check-closure", help="Verify signed cache closures of changed version records"
    )
    check.add_argument("--base", required=True)
    check.add_argument("--head", required=True)
    check.set_defaults(operation=check_closure)
    size = operations.add_parser(
        "measure", help="Report the compressed cache size of the record closures"
    )
    size.add_argument("--nixpkgs-rev", action="append", metavar="REV")
    size.set_defaults(operation=measure)
    args = parser.parse_args()

    try:
        with TemporaryDirectory() as directory:
            return args.operation(args, Cache(directory))
    except (
        HTTPException,
        KeyError,
        OSError,
        ValueError,
        subprocess.CalledProcessError,
    ) as error:
        print(error, *getattr(error, "__notes__", []), file=sys.stderr)
        return 254


if __name__ == "__main__":
    sys.exit(main())
