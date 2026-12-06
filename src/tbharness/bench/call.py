"""Launching a scoring program, and comparing what it wrote with a landed score.

A scoring program is a plain file under `scoring/`, run by the interpreter of the scoring
environment its scenario is scored in at one benchmark version (`pins.Pin.scored_in`). The
harness passes it folders and files, and reads back one JSON document: provenance fields, and
under `output` the benchmark's own result unchanged.

The interpreter is started with `-E -s -B`: no `PYTHONPATH`, no user site-packages, no
bytecode written beside the program. A benchmark checkout on the caller's path therefore
cannot stand in for the one the environment holds.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from ..errors import Refusal
from . import envs


class ScoringFailed(Refusal):
    """A scoring program failed, or reported a benchmark other than the pinned one."""


def _launch(python, program, arguments):
    command = [str(python), "-E", "-s", "-B", str(program), *arguments]
    done = subprocess.run(command, check=False, capture_output=True, text=True)
    if done.returncode != 0:
        message = (done.stderr or done.stdout).strip()
        raise ScoringFailed(f"{program} failed with exit status {done.returncode}:\n{message}")


def _read(out, pin):
    with open(out, encoding="utf-8") as handle:
        result = json.load(handle)
    expected = {"version": pin.version, "commit": pin.commit}
    if result.get("benchmark") != expected:
        raise ScoringFailed(
            f"{out}: scored with benchmark {result.get('benchmark')}, the pin is {expected}"
        )
    return result


def score(root, pin, scenario, call, predictions, truth, arguments, out):
    """Run one call of a scenario's scoring program; return the document it wrote to `out`."""
    program = Path(root) / pin.program(scenario)
    if not program.is_file():
        raise ScoringFailed(f"{program} does not exist")
    _launch(
        envs.interpreter(pin.scored_in(scenario)),
        program,
        [
            *("--call", call),
            *("--predictions", str(predictions)),
            *("--truth", str(truth)),
            *("--args", str(arguments)),
            *("--out", str(out)),
        ],
    )
    return _read(out, pin)


def method_readable_files(root, pin, scenario, corpus_folder, work):
    """The files of a corpus folder that a method may read, by the benchmark's own rule
    (`allowlist.method_readable_files`), asked of the scoring environment. `work` is a folder
    for the call's own files. The corpus folder holds no truth when this is asked on a method
    host; the program's `--truth` argument is only the name of its corpus folder."""
    work = Path(work)
    (work / "no-predictions").mkdir(parents=True, exist_ok=True)
    arguments = work / "method-readable-args.json"
    arguments.write_text("{}", encoding="utf-8")
    result = score(
        root,
        pin,
        scenario,
        "method_readable_files",
        work / "no-predictions",
        corpus_folder,
        arguments,
        work / "method-readable.json",
    )
    files = result["output"]["files"]
    if not isinstance(files, list) or not all(isinstance(name, str) for name in files):
        raise ScoringFailed(f"{pin.program(scenario)} did not return a list of files")
    return files


def headline(root, environment, vectors, out):
    """Run the benchmark's own five-seed summary on the vectors in the file `vectors`, in
    one scoring environment of a version."""
    program = Path(root) / environment.pin.headline
    if not program.is_file():
        raise ScoringFailed(f"{program} does not exist")
    _launch(envs.interpreter(environment), program, ["--vectors", str(vectors), "--out", str(out)])
    return _read(out, environment.pin)


def first_difference(scored, landed, where="output"):
    """Where two JSON values first differ, or None if they are equal exactly.

    Exactly means: the same types (1 and 1.0 differ, as do true and 1), the same keys, the same
    lengths, and for numbers the same bits (0.0 and -0.0 differ).
    """
    if type(scored) is not type(landed):
        return f"{where}: {type(scored).__name__} {scored!r} against {type(landed).__name__} {landed!r}"
    if isinstance(scored, dict):
        for key in sorted(set(scored) | set(landed)):
            if key not in landed:
                return f"{where}.{key}: not in the landed score"
            if key not in scored:
                return f"{where}.{key}: only in the landed score"
            found = first_difference(scored[key], landed[key], f"{where}.{key}")
            if found:
                return found
        return None
    if isinstance(scored, list):
        if len(scored) != len(landed):
            return f"{where}: {len(scored)} items against {len(landed)}"
        for index, (a, b) in enumerate(zip(scored, landed, strict=True)):
            found = first_difference(a, b, f"{where}[{index}]")
            if found:
                return found
        return None
    if isinstance(scored, float):
        return None if scored.hex() == landed.hex() else f"{where}: {scored!r} against {landed!r}"
    return None if scored == landed else f"{where}: {scored!r} against {landed!r}"
