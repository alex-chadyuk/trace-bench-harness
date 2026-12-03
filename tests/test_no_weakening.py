"""Nothing weakens the barrier (PRD Non-Negotiable 5: "there is no setting that runs a method
without the barrier"; acceptance scenario 10: "and no setting makes it run").

A rule of this kind cannot be shown by running something, so it is shown by reading: the
command line, the signatures and the source of the modules the barrier is made of."""

import argparse
import inspect
import re
from pathlib import Path

from tbharness import cli, launch
from tbharness.corpus import fetch
from tbharness.isolate import build, canary, docker

SRC = Path(__file__).resolve().parents[1] / "src" / "tbharness"
BARRIER = sorted(
    [
        SRC / "launch.py",
        *(SRC / "isolate").glob("*.py"),
        *(SRC / "host").glob("*.py"),
        *(SRC / "corpus").glob("*.py"),
    ]
)
# Words an option that weakened the barrier would be named with.
WEAKENING = (
    "skip",
    "unsafe",
    "insecure",
    "force",
    "allow",
    "disable",
    "without",
    "trust",
    "bypass",
    "override",
    "no-",
    "privileged",
    "network",
    "marks",
    "preflight",
    "isolat",
)


def _leaves(parser, above=()):
    registries = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    if not registries:
        yield " ".join(above), parser
    for registry in registries:
        for name, child in registry.choices.items():
            yield from _leaves(child, (*above, name))


def _options(parser):
    return sorted(o for action in parser._actions for o in action.option_strings if o != "-h")


def test_no_sub_command_has_an_option_that_weakens_the_barrier():
    for name, parser in _leaves(cli.build_parser()):
        for option in _options(parser):
            for word in WEAKENING:
                assert word not in option, f"tbh {name} {option}"


def test_the_barriers_sub_commands_take_exactly_these_options():
    """Adding an option to one of these is a decision, made here in the open."""
    options = {name: _options(parser) for name, parser in _leaves(cli.build_parser())}
    corpus = ["--benchmark", "--cache", "--help", "--root", "--rung", "--seed", "--variant"]
    assert options["host marks"] == ["--help"]
    assert options["host declare-truth"] == ["--corpus", "--help"]
    assert options["host check"] == sorted(
        [
            "--help",
            "--root",
            "--device",
            "--work",
            "--memory-gib",
            "--processes",
            "--seconds",
            "--threads",
        ]
    )
    assert options["env build"] == sorted(
        ["--help", "--root", "--adapter", "--memory-gib", "--processes", "--minutes"]
    )
    assert options["fetch method"] == sorted([*corpus, "--reads"])
    assert options["fetch prior"] == corpus and options["fetch truth"] == corpus
    assert not any(name.startswith(("host clear", "host unmark", "host reset")) for name in options)


def test_no_function_of_the_barrier_has_a_parameter_with_a_value_of_its_own():
    """A parameter with a default is a setting someone can leave out. The functions that
    refuse have none, so there is no call that reaches them half-asked."""
    for function in (
        launch.launch,
        launch.admit,
        launch.container,
        launch.check_host,
        canary.preflight,
        canary.judge,
        docker.created,
        docker.faults,
        docker.create_arguments,
        fetch.open_door,
        fetch.Fetcher.fetch_truth,
        fetch.Fetcher.fetch_method,
        build.build,
    ):
        for parameter in inspect.signature(function).parameters.values():
            assert parameter.default is parameter.empty, (
                f"{function.__qualname__}({parameter.name})"
            )
            assert parameter.kind is parameter.POSITIONAL_OR_KEYWORD, function.__qualname__


def test_the_barrier_reads_no_environment_variable():
    """No variable moves the marks folder, skips the preflight or changes a flag: the barrier's
    modules never read the environment. Its one mention is where the runtime's client is
    handed the harness's own environment, with one planted variable added."""
    mentions = []
    for path in BARRIER:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\benviron\b|getenv|expanduser|expandvars|\bputenv\b", line):
                mentions.append((path.name, number, line.strip()))
    assert [(name, line) for name, _, line in mentions] == [
        ("docker.py", "environment = {**os.environ, planted[0]: planted[1]}")
    ], mentions


def test_the_fixed_folders_are_named_once_and_reached_one_way():
    """A sub-command reaches the marks and the environments only through `of_this_host()`,
    which takes no argument. Nothing in the package builds either on a folder of its own."""
    built = {"Marks(": [], "Environments(": []}
    for path in sorted(SRC.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        for constructor in built:
            if re.search(rf"(?<![A-Za-z_.]){re.escape(constructor)}", text):
                built[constructor].append(str(path.relative_to(SRC)))
    assert built == {"Marks(": ["host/marks.py"], "Environments(": ["isolate/build.py"]}
    for path in sorted((SRC / "commands").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        assert "fixed_root" not in text and "Marks(" not in text, path.name


def test_the_fixed_flags_are_not_fields_of_a_container():
    """What is the same for every container cannot be asked for differently."""
    fields = set(docker.Container.__dataclass_fields__)
    assert fields == {
        "image",
        "command",
        "mounts",
        "environment",
        "user",
        "workdir",
        "network",
        "memory_bytes",
        "processes",
        "gpu",
    }
    source = inspect.getsource(docker.create_arguments)
    for flag in (
        '"--read-only"',
        '"--cap-drop", "ALL"',
        '"no-new-privileges"',
        '"--ipc", "none"',
        '"--ulimit", "msgqueue=0"',
    ):
        assert flag in source, flag
    assert "if " not in source.split("for mount in")[0]  # none of the fixed flags is conditional


def test_a_method_container_is_always_described_without_a_network():
    source = inspect.getsource(launch.container)
    assert "network=NETWORK_NONE" in source and "NETWORK_BRIDGE" not in inspect.getsource(launch)
