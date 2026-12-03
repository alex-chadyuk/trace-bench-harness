"""An adapter's declaration: `adapters/<name>/adapter.toml`.

An adapter supplies a declaration and a program (PRD, Interface 2). The declaration says what
the algorithm is and what its process is to be given; the harness reads it by hand, so that a
faulty one is refused with the name of the first field that is missing or wrong.

    name, version, form, licence      what the roster shows; form is one of FORMS
    repository, commit                the algorithm's pinned code; a built-in adapter has none
    environment, program              the recipe folder and the program file, beside this file
    needs_gpu                         whether its container is given the graphics device
    fetch                             files the program would otherwise download as it runs
    [settings]                        every setting and its type; a changed list is a new version
    [[entries]]                       the roster entries it registers, each with:
        name                          <arm>/<path>/<cut>, the entry's coordinate
        scenario, information_class, emits (scores | graph)
        reads                         corpus paths its process is given; may name {grain} and
                                      any setting, as in "views/{ordering}-{grain}"
        prior                         whether its inputs hold the deployment-topology prior
        bound                         settings this entry fixes by being this entry

There is one level of isolation and every adapter gets it: the declaration has no field that
asks for less.
"""

from __future__ import annotations

import re
import string
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from . import canon
from .errors import Refusal

ADAPTERS = Path("adapters")
DECLARATION = "adapter.toml"
FORMS = ("as shipped", "lab-modified", "lab reimplementation", "built-in")
BUILT_IN = "built-in"
CLASSES = ("data only", "data plus a prior", "reference")
DATA_ONLY = "data only"
EMITS = ("scores", "graph")
FIELDS = (
    "name",
    "version",
    "form",
    "licence",
    "environment",
    "program",
    "needs_gpu",
    "fetch",
    "settings",
    "entries",
)
ALGORITHM_FIELDS = ("repository", "commit")
ENTRY_FIELDS = ("name", "scenario", "information_class", "emits", "reads", "prior", "bound")
FETCH_FIELDS = ("name", "url", "sha256")
GRAIN = "grain"

_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
_SETTING = re.compile(r"[a-z][a-z0-9_]*")
_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_KIND = re.compile(r"(str|int|float|bool)|list\[(str|int|float|bool)\]")
_COMMIT = re.compile(r"[0-9a-f]{40}")


class DeclarationRefused(Refusal):
    """An adapter's declaration is faulty, or a run asks of it something it does not declare."""


@dataclass(frozen=True)
class Entry:
    name: str
    scenario: str
    information_class: str
    emits: str
    reads: tuple
    prior: bool
    bound: dict


@dataclass(frozen=True)
class Adapter:
    folder: Path
    name: str
    version: int
    form: str
    licence: str
    repository: object  # None for a built-in adapter
    commit: object
    environment: str
    program: str
    needs_gpu: bool
    fetch: tuple
    settings: dict  # setting -> declared type
    entries: tuple

    @property
    def environment_folder(self):
        return self.folder / self.environment

    @property
    def program_file(self):
        return self.folder / self.program

    def entry(self, name):
        for entry in self.entries:
            if entry.name == name:
                return entry
        raise DeclarationRefused(
            f"adapter {self.name} registers no entry {name!r}; it registers "
            f"{[entry.name for entry in self.entries]}"
        )

    def settings_document(self, entry, values):
        """The settings file of one process: every declared setting, each coerced to its
        declared type, and nothing else. `values` are the plan's fixed settings and the chosen
        ones; the entry's bound settings are added, and may not be given again."""
        if not isinstance(values, dict):
            raise DeclarationRefused("settings are not an object")
        given = dict(entry.bound)
        for name in sorted(values):
            if name not in self.settings:
                raise DeclarationRefused(
                    f"setting {name!r} is not one adapter {self.name} declares "
                    f"({sorted(self.settings)})"
                )
            if name in entry.bound:
                raise DeclarationRefused(
                    f"setting {name!r} is bound by entry {entry.name} and cannot be given"
                )
            given[name] = values[name]
        for name in self.settings:
            if name not in given:
                raise DeclarationRefused(f"setting {name!r} is not given a value")
        return {
            name: canon.coerce(given[name], self.settings[name], f"settings.{name}")
            for name in sorted(self.settings)
        }

    def reads(self, entry, settings, grain):
        """The corpus paths an entry's process is given, with `{grain}` and settings filled
        in. Each is a relative path inside the corpus, with no `..`."""
        values = {**{name: str(value) for name, value in settings.items()}, GRAIN: grain}
        resolved = []
        for template in entry.reads:
            path = template.format_map(values)
            pure = PurePosixPath(path)
            if pure.is_absolute() or ".." in pure.parts or str(pure) != path or path in ("", "."):
                raise DeclarationRefused(
                    f"entry {entry.name}: read {template!r} resolves to {path!r}, which is not "
                    "a plain relative path inside the corpus"
                )
            resolved.append(path)
        return resolved


def check_landed_settings(adapter, entry_name, fixed, chosen):
    """An entry's settings are exactly its adapter's declared list: every declared setting is
    fixed in the conditions, chosen in the freeze, or bound by the entry, and none is named
    twice or undeclared. Refused otherwise, naming the setting."""
    entry = adapter.entry(entry_name)
    places = {"conditions": set(fixed), "freeze": set(chosen), "entry": set(entry.bound)}
    seen = {}
    for place, names in places.items():
        for name in sorted(names):
            if name not in adapter.settings:
                raise DeclarationRefused(
                    f"setting {name!r} (in the {place}) is not one adapter {adapter.name} "
                    f"version {adapter.version} declares"
                )
            if name in seen:
                raise DeclarationRefused(
                    f"setting {name!r} is given by the {seen[name]} and by the {place}"
                )
            seen[name] = place
    for name in adapter.settings:
        if name not in seen:
            raise DeclarationRefused(
                f"setting {name!r}, which adapter {adapter.name} version {adapter.version} "
                "declares, is neither fixed nor chosen"
            )


def _require(table, fields, where):
    for field in fields:
        if field not in table:
            raise DeclarationRefused(f"{where}: {field!r} is missing")


def _text(table, field, where):
    if not isinstance(table[field], str) or not table[field]:
        raise DeclarationRefused(f"{where}: {field} is not a non-empty string")
    return table[field]


def _inside(folder, relative, where, what):
    pure = PurePosixPath(relative)
    if pure.is_absolute() or ".." in pure.parts:
        raise DeclarationRefused(f"{where}: {what} {relative!r} is not inside the adapter's folder")
    return relative


def _entry(table, settings, where):
    if not isinstance(table, dict):
        raise DeclarationRefused(f"{where} is not a table")
    _require(table, ENTRY_FIELDS, where)
    unknown = sorted(set(table) - set(ENTRY_FIELDS))
    if unknown:
        raise DeclarationRefused(f"{where}: unknown field(s) {unknown}")
    name = _text(table, "name", where)
    if not all(_SEGMENT.fullmatch(part) for part in name.split("/")):
        raise DeclarationRefused(f"{where}: name {name!r} is not a roster entry's name")
    scenario = _text(table, "scenario", where)
    if not _NAME.fullmatch(scenario):
        raise DeclarationRefused(f"{where}: scenario {scenario!r} is not a scenario's name")
    if table["information_class"] not in CLASSES:
        raise DeclarationRefused(f"{where}: information_class is not one of {CLASSES}")
    if table["emits"] not in EMITS:
        raise DeclarationRefused(f"{where}: emits is not one of {EMITS}")
    reads = table["reads"]
    if not isinstance(reads, list) or not all(isinstance(r, str) and r for r in reads):
        raise DeclarationRefused(f"{where}: reads is not a list of paths")
    for template in reads:
        for _, placeholder, spec, conversion in string.Formatter().parse(template):
            if placeholder is None:
                continue
            if placeholder != GRAIN and placeholder not in settings or spec or conversion:
                raise DeclarationRefused(
                    f"{where}: read {template!r} names {{{placeholder}}}, which is neither "
                    f"{{{GRAIN}}} nor a declared setting"
                )
    if not isinstance(table["prior"], bool):
        raise DeclarationRefused(f"{where}: prior is not true or false")
    if table["prior"] and table["information_class"] == DATA_ONLY:
        raise DeclarationRefused(
            f"{where}: a {DATA_ONLY!r} entry is not given the prior (prior = true)"
        )
    bound = table["bound"]
    if not isinstance(bound, dict):
        raise DeclarationRefused(f"{where}: bound is not a table")
    for setting in sorted(bound):
        if setting not in settings:
            raise DeclarationRefused(f"{where}: bound setting {setting!r} is not declared")
        bound[setting] = canon.coerce(bound[setting], settings[setting], f"{where}.{setting}")
    return Entry(
        name=name,
        scenario=scenario,
        information_class=table["information_class"],
        emits=table["emits"],
        reads=tuple(reads),
        prior=table["prior"],
        bound=dict(bound),
    )


def load(folder):
    """The declaration in an adapter's folder."""
    folder = Path(folder)
    where = folder / DECLARATION
    if not where.is_file():
        raise DeclarationRefused(f"{where} does not exist")
    with open(where, "rb") as handle:
        table = tomllib.load(handle)
    _require(table, FIELDS, where)
    unknown = sorted(set(table) - set(FIELDS) - set(ALGORITHM_FIELDS))
    if unknown:
        raise DeclarationRefused(f"{where}: unknown field(s) {unknown}")
    name = _text(table, "name", where)
    if not _NAME.fullmatch(name) or name != folder.name:
        raise DeclarationRefused(f"{where}: name {name!r} is not the name of its folder")
    version = table["version"]
    if type(version) is not int or version < 1:
        raise DeclarationRefused(f"{where}: version {version!r} is not an integer from 1")
    if table["form"] not in FORMS:
        raise DeclarationRefused(f"{where}: form is not one of {FORMS}")
    built_in = table["form"] == BUILT_IN
    for field in ALGORITHM_FIELDS:
        if built_in and field in table:
            raise DeclarationRefused(
                f"{where}: a built-in adapter is its own algorithm and names no {field}"
            )
        if not built_in and field not in table:
            raise DeclarationRefused(f"{where}: {field!r} is missing")
    if not built_in and not _COMMIT.fullmatch(_text(table, "commit", where)):
        raise DeclarationRefused(f"{where}: commit is not a full commit hash")
    if not isinstance(table["needs_gpu"], bool):
        raise DeclarationRefused(f"{where}: needs_gpu is not true or false")

    settings = table["settings"]
    if not isinstance(settings, dict):
        raise DeclarationRefused(f"{where}: settings is not a table")
    for setting, kind in settings.items():
        if not _SETTING.fullmatch(setting) or setting == GRAIN:
            raise DeclarationRefused(f"{where}: {setting!r} cannot be a setting's name")
        if not isinstance(kind, str) or not _KIND.fullmatch(kind):
            raise DeclarationRefused(f"{where}: settings.{setting} has no known type ({kind!r})")

    fetch = table["fetch"]
    if not isinstance(fetch, list):
        raise DeclarationRefused(f"{where}: fetch is not a list")
    for index, item in enumerate(fetch):
        if not isinstance(item, dict) or sorted(item) != sorted(FETCH_FIELDS):
            raise DeclarationRefused(f"{where}: fetch[{index}] does not hold {FETCH_FIELDS}")

    entries = table["entries"]
    if not isinstance(entries, list) or not entries:
        raise DeclarationRefused(f"{where}: no [[entries]]")
    read = tuple(
        _entry(entry, settings, f"{where}: entries[{index}]") for index, entry in enumerate(entries)
    )
    names = [entry.name for entry in read]
    if len(set(names)) != len(names):
        raise DeclarationRefused(f"{where}: two entries share a name")

    adapter = Adapter(
        folder=folder,
        name=name,
        version=version,
        form=table["form"],
        licence=_text(table, "licence", where),
        repository=None if built_in else _text(table, "repository", where),
        commit=None if built_in else table["commit"],
        environment=_inside(folder, _text(table, "environment", where), where, "environment"),
        program=_inside(folder, _text(table, "program", where), where, "program"),
        needs_gpu=table["needs_gpu"],
        fetch=tuple(tuple(sorted(item.items())) for item in fetch),
        settings=dict(settings),
        entries=read,
    )
    if not adapter.environment_folder.is_dir():
        raise DeclarationRefused(f"{where}: environment {adapter.environment!r} is not a folder")
    if not adapter.program_file.is_file():
        raise DeclarationRefused(f"{where}: program {adapter.program!r} is not a file")
    return adapter


def find(root, name):
    """The adapter called `name` in the harness checkout at `root`."""
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        raise DeclarationRefused(f"{name!r} is not an adapter's name")
    return load(Path(root) / ADAPTERS / name)


def every(root):
    """Every adapter of a checkout, by name. Empty for a checkout that holds none."""
    folder = Path(root) / ADAPTERS
    if not folder.is_dir():
        return {}
    return {
        path.name: load(path) for path in sorted(folder.iterdir()) if (path / DECLARATION).is_file()
    }


def declaring(root, entry_name):
    """The adapter that registers a roster entry, or None if no adapter of the checkout does."""
    for adapter in every(root).values():
        if any(entry.name == entry_name for entry in adapter.entries):
            return adapter
    return None
