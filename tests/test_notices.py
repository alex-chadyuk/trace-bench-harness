# Adapted from Mathugo/seq2cause@9d1f66767bc634b1 benchmarks/trace-bench (MIT) -- see NOTICE
"""Non-Negotiable 14: copied or adapted code keeps its licence notice and names its source
commit in a tracked file.

`NOTICE` carries both licence notices. `SOURCES.md` lists every adapted file with its source.
Every adapted file opens with the header of each work it derives from. The owner's review of
each pull request remains the check that nothing was copied without a header."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PREDECESSOR = "Mathugo/seq2cause@9d1f66767bc634b1"
SIBLING = "alex-chadyuk/trace-cmi-bench@f54776a"
PREDECESSOR_HEADER = f"# Adapted from {PREDECESSOR} benchmarks/trace-bench (MIT) -- see NOTICE"
PREDECESSOR_RCA_HEADER = (
    f"# Adapted from {PREDECESSOR} benchmarks/trace-bench-rca (MIT) -- see NOTICE"
)
SIBLING_HEADER = f"# Adapted from {SIBLING} (MIT) -- see NOTICE"
KNOWN_HEADERS = {PREDECESSOR_HEADER, PREDECESSOR_RCA_HEADER, SIBLING_HEADER}

SOURCE_ROW = re.compile(r"^\| `([^`]+)` \| `([^`]+)` \| (yes|no) \|$")


def _adapted_files():
    """Every Python file whose opening lines say it is adapted, with those lines."""
    found = {}
    folders = [ROOT / name for name in ("src", "tests", "scoring", "adapters")]
    for folder in (f for f in folders if f.is_dir()):
        for path in sorted(folder.rglob("*.py")):
            head = path.read_text(encoding="utf-8").splitlines()[:3]
            headers = [line for line in head if line.startswith("# Adapted from")]
            if headers:
                found[str(path.relative_to(ROOT))] = headers
    return found


def _source_rows():
    rows = {}
    for line in (ROOT / "SOURCES.md").read_text(encoding="utf-8").splitlines():
        match = SOURCE_ROW.match(line)
        if match:
            rows[match.group(1)] = (match.group(2), match.group(3) == "yes")
    return rows


def test_the_licence_is_mit():
    assert "MIT License" in (ROOT / "LICENSE").read_text(encoding="utf-8")


def test_notice_names_both_sources_and_keeps_both_copyright_lines():
    text = (ROOT / "NOTICE").read_text(encoding="utf-8")
    assert "Mathugo/seq2cause" in text
    assert "9d1f66767bc634b14df2e94002ad78afe1cc5af0" in text
    assert "alex-chadyuk/trace-cmi-bench" in text
    assert "f54776a" in text
    assert "Copyright (c) 2026 Alex Chadyuk\n" in text
    assert "Copyright (c) 2026 Alex Chadyuk, Hugo Math, Alicia Zhang, and Roy Kucukates" in text
    assert text.count("Permission is hereby granted, free of charge") == 2


def test_every_adapted_file_carries_a_known_header():
    for name, headers in _adapted_files().items():
        assert set(headers) <= KNOWN_HEADERS, f"{name}: unknown header {headers}"
        assert headers[0] in (PREDECESSOR_HEADER, PREDECESSOR_RCA_HEADER), name


def test_sources_lists_exactly_the_adapted_files():
    assert sorted(_source_rows()) == sorted(_adapted_files())


def test_sources_agrees_with_each_header():
    adapted = _adapted_files()
    for name, (source_path, via_sibling) in _source_rows().items():
        folder = source_path.split("/")[1]
        expected = PREDECESSOR_HEADER if folder == "trace-bench" else PREDECESSOR_RCA_HEADER
        assert adapted[name][0] == expected, name
        assert (SIBLING_HEADER in adapted[name]) == via_sibling, name
