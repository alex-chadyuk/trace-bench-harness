"""The command itself: `tbh hygiene` reports what the guard library finds."""

import subprocess

from tbharness import __version__, cli
from tbharness.errors import Refusal


def _repository(tmp_path):
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    return tmp_path


def test_hygiene_passes_on_a_clean_tree(tmp_path, capsys):
    root = _repository(tmp_path)
    (root / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
    assert cli.main(["hygiene", "--root", str(root)]) == 0
    assert capsys.readouterr().out == ""


def test_hygiene_fails_and_prints_the_file(tmp_path, capsys):
    root = _repository(tmp_path)
    (root / "fix.patch").write_text("anything\n", encoding="utf-8")
    assert cli.main(["hygiene", "--root", str(root)]) == 1
    assert capsys.readouterr().out == "fix.patch: a patch file\n"


def test_version(capsys):
    try:
        cli.main(["--version"])
    except SystemExit as stop:
        assert stop.code == 0
    assert capsys.readouterr().out == f"tbh {__version__}\n"


def test_a_refusal_is_printed_and_exits_1(monkeypatch, capsys):
    def refuse(args):
        raise Refusal("the entry is missing 'format'")

    parser = cli.build_parser()
    monkeypatch.setattr(cli, "build_parser", lambda: parser)
    monkeypatch.setattr(parser, "parse_args", lambda argv: type("Args", (), {"handler": refuse}))
    assert cli.main([]) == 1
    assert capsys.readouterr().err == "tbh: refused: the entry is missing 'format'\n"
