"""Describing a run: what its hosts must provide, and what each of them does.

`describe` turns a resolved plan into one document. For each host the run needs, numbered and
never named, it lists the environments to build, the inputs to fetch, and the host's steps in
order: which of them read truth, the exact command of every method process with every setting
explicit, both caps with their estimates, and the waits for another host. It names no host,
account or storage location (PRD, Interface; acceptance scenario 33): the hosts of a run find
each other through a transfer store whose location is given to each when it starts.

For a given corpus a host either runs methods or holds truth. A method host never holds truth
and a truth host never runs a method, so every run has at least one of each:

    route A, something is chosen on validation      host 1 (method)   host 2 (truth)
        validation read, one per candidate ───────▶ wait
        wait                                        fetch truth; cut and score each candidate;
                                                    apply the plan's rule; write the freeze
        test read, with the chosen settings ◀────── publish the chosen settings
        ──────────────────────────────────────────▶ cut at the frozen value; score

    route A, only the cut is chosen                 host 1 (method)   host 2 (truth)
        validation read ──────────────────────────▶ wait
        write the chosen settings, which are        fetch truth; cut and score at each value;
        empty; test read                            apply the plan's rule; write the freeze
        ──────────────────────────────────────────▶ cut at the frozen value; score

    route B, nothing is chosen
        write the freeze; test read ──────────────▶ fetch truth; score

With `method_hosts = "split"`, host 1 stops after its validation reads and a third host, also
a method host, waits for the chosen settings and reads test.

**An entry that chooses only its cut** (its plan sweeps no setting and states a rule for the
cut) gives the method process that reads test nothing chosen on validation: the harness
applies the cut itself, in the score step. Its freeze is therefore ordered against test
scoring and not against the test read (owner's ruling, 2026-12-09, built on the owner's word
of 2026-12-17). The method host does not wait: it writes the chosen settings itself, which
are empty and follow from the plan alone, and reads test. The truth host writes the freeze
after validation scoring as for any route-A point, publishes nothing to the method host, and
scores test only from a freeze that is written. A plan that requires committed freezes keeps
the order against the test read for every point, this kind included.

`check` is the first of the three refusals of Non-Negotiable 5: a description that puts a
method step and a truth-reading step of one corpus on one host, in either order, is refused,
naming the step (acceptance scenario 10). Nobody writes a description by hand, so `check` is
also run on every description a host is asked to carry out.
"""

from __future__ import annotations

from . import canon, hygiene, launch
from . import plan as plans
from .errors import Refusal
from .isolate import build
from .isolate import image as base_image
from .transfer import rendezvous

FORMAT = 1
METHOD, TRUTH = rendezvous.METHOD, rendezvous.TRUTH
PREDICT, SEND, WAIT = "predict", "send", "wait"
FETCH_TRUTH, SCORE_VALIDATION, FREEZE, SCORE_TEST = (
    "fetch-truth",
    "score-validation",
    "freeze",
    "score-test",
)
# A method host's own step where only the cut is chosen: it writes the chosen settings.
WRITE_CHOSEN = "write-chosen-settings"
KINDS = (PREDICT, SEND, WAIT, FETCH_TRUTH, SCORE_VALIDATION, FREEZE, SCORE_TEST, WRITE_CHOSEN)
VALIDATION, CHOSEN, TEST, RESULT, FROZEN = (
    "validation",
    "chosen-settings",
    "test",
    "result",
    "freeze",
)
VAL_PREDICT, VAL_SCORE, FREEZE_STEP, TEST_READ, TEST_SCORE = (
    "val-predict",
    "val-score",
    "freeze",
    "test-read",
    "test-score",
)
CHOSEN_STEP = "chosen-settings"  # the step of kind WRITE_CHOSEN
# What a point's freeze is ordered against: its test read, or, where only the cut is chosen,
# the scoring of test.
BEFORE_TEST_READ, BEFORE_TEST_SCORING = "test-read", "test-scoring"
FIELDS = ("format", "plan", "scenario", "benchmark", "waits", "points", "not_run", "hosts")


class DescriptionRefused(Refusal):
    """A run's description breaks the host rule, or is not a description."""


def run_id(document):
    """A run's identifier: the description's own content, so that two runs meet in a
    transfer store only if they are the same run."""
    return "run-" + canon.hash_of(document).removeprefix(canon.PREFIX)[:16]


def _text(value):
    """A number as it is written on a command line."""
    return repr(float(value)) if isinstance(value, float) else str(value)


def _candidate_step(index, count):
    return VAL_PREDICT if count == 1 else f"{VAL_PREDICT}-{index}"


def chooses_only_its_cut(point, plan):
    """Whether a point's freeze is ordered against test scoring: something is chosen on
    validation, no setting is swept, so that what is chosen is the cut alone, and the plan
    does not require committed freezes."""
    return (
        point.route == plans.ROUTE_A
        and not point.plan_entry.sweep
        and not plan.require_committed_freeze
    )


def _point(point, plan):
    entry, plan_entry = point.entry, point.plan_entry
    candidates = point.candidates() if point.route == plans.ROUTE_A else []
    return {
        "coordinates": point.coordinates.as_document(),
        "conditions": point.conditions,
        "conditions_digest": point.digest,
        "corpus": point.corpus.name,
        "adapter": {"name": point.adapter.name, "version": point.adapter.version},
        "emits": entry.emits,
        "prior": entry.prior,
        "device": "gpu" if point.adapter.needs_gpu else "none",
        "route": point.route,
        "label": point.label,
        "supersedes": point.supersedes,
        "mode": plan_entry.mode,
        "budget": plan_entry.budget,
        "fixed": point.conditions["settings"],
        "sweep": {name: list(values) for name, values in sorted(plan_entry.sweep.items())},
        "cut": plan_entry.cut,
        "select": plan_entry.select,
        "caps": plan_entry.caps,
        "estimates": plan_entry.estimates,
        "require_committed_freeze": plan.require_committed_freeze,
        "freeze_before": (
            BEFORE_TEST_SCORING if chooses_only_its_cut(point, plan) else BEFORE_TEST_READ
        ),
        "candidates": [
            {"step": _candidate_step(index, len(candidates)), "settings": settings}
            for index, settings in enumerate(candidates)
        ],
    }


def _step(point_name, name, kind, corpus, reads_truth, **more):
    return {
        "step": f"{point_name}/{name}",
        "point": point_name,
        "name": name,
        "kind": kind,
        "corpus": corpus,
        "reads_truth": reads_truth,
        **more,
    }


def _predict(point, name, split, settings, environment):
    built = build.Built(environment, "", "")
    command = launch.command(
        point.adapter, point.entry, built, "predict", point.grain, split, point.corpus.seed
    )
    return _step(
        point.name,
        name,
        PREDICT,
        point.corpus.name,
        False,
        split=split,
        command=command,
        settings=settings,
        caps=point.plan_entry.caps,
        estimates=point.plan_entry.estimates,
    )


def _send(point, crossing, of):
    return _step(
        point.name,
        f"send-{crossing}",
        SEND,
        point.corpus.name,
        False,
        area=rendezvous.FROM_METHOD,
        key=f"{point.name}/{crossing}",
        of=of,
    )


def _wait(point, area, crossing, plan, reads_truth):
    return _step(
        point.name,
        f"wait-{crossing}",
        WAIT,
        point.corpus.name,
        reads_truth,
        area=area,
        key=f"{point.name}/{crossing}",
        longest_minutes=plan.longest_wait_minutes,
        poll_seconds=plan.poll_seconds,
    )


def _validation_steps(point, python):
    """A method host's validation reads of one route-A point, and their crossing."""
    steps, names = [], []
    candidates = point.candidates()
    for index, swept in enumerate(candidates):
        name = _candidate_step(index, len(candidates))
        settings = point.adapter.settings_document(point.entry, {**point.plan_entry.fixed, **swept})
        steps.append(_predict(point, name, "val", settings, python))
        names.append(name)
    return [*steps, _send(point, VALIDATION, names)]


def _test_steps(point, plan, python):
    """A method host's test read of one point, and its crossing."""
    settings = {
        "fixed": point.conditions["settings"],
        "bound": dict(point.entry.bound),
        "chosen_from": {name: list(v) for name, v in sorted(point.plan_entry.sweep.items())},
    }
    read = _predict(point, TEST_READ, "test", settings, python)
    if point.route == plans.ROUTE_B:
        frozen = _step(point.name, FREEZE_STEP, FREEZE, point.corpus.name, False)
        return [frozen, read, _send(point, TEST, [FREEZE_STEP, TEST_READ])]
    if chooses_only_its_cut(point, plan):
        # nothing chosen reaches the method process: no wait for the truth host
        settled = _step(point.name, CHOSEN_STEP, WRITE_CHOSEN, point.corpus.name, False)
        return [settled, read, _send(point, TEST, [CHOSEN_STEP, TEST_READ])]
    waiting = _wait(point, rendezvous.TO_METHOD, CHOSEN, plan, False)
    return [waiting, read, _send(point, TEST, [TEST_READ])]


def _truth_steps(points, plan):
    """A truth host's steps: every validation scored and frozen first, then every test."""
    steps, fetched = [], set()

    def fetch(point):
        if point.corpus.name in fetched:
            return []
        fetched.add(point.corpus.name)
        return [_step(point.corpus.path, FETCH_TRUTH, FETCH_TRUTH, point.corpus.name, True)]

    for point in points:
        if point.route != plans.ROUTE_A:
            continue
        corpus = point.corpus.name
        steps.append(_wait(point, rendezvous.FROM_METHOD, VALIDATION, plan, False))
        steps += fetch(point)
        steps.append(_step(point.name, VAL_SCORE, SCORE_VALIDATION, corpus, True))
        # where only the cut is chosen, nothing is published to the method host
        publishes = None if chooses_only_its_cut(point, plan) else f"{point.name}/{CHOSEN}"
        steps.append(_step(point.name, FREEZE_STEP, FREEZE, corpus, True, publishes=publishes))
    for point in points:
        steps.append(_wait(point, rendezvous.FROM_METHOD, TEST, plan, False))
        steps += fetch(point)
        steps.append(_step(point.name, TEST_SCORE, SCORE_TEST, point.corpus.name, True))
    return steps


def _environments(points, plan, side):
    commands = [["tbh", "bench", "env", "build", "--root", ".", "--benchmark", plan.benchmark]]
    if side == METHOD:
        caps = plan.environment_build
        for name in sorted({point.adapter.name for point in points}):
            commands.append(
                [
                    *("tbh", "env", "build", "--root", ".", "--adapter", name),
                    *("--memory-gib", _text(caps["memory_gib"])),
                    *("--processes", _text(caps["processes"])),
                    *("--minutes", _text(caps["minutes"])),
                ]
            )
    return commands


def _inputs(points, side):
    """What a host fetches: by corpus, the method tier's paths and whether the prior is
    wanted; or the truth."""
    by_corpus = {}
    for point in points:
        wanted = by_corpus.setdefault(point.corpus.name, {"reads": set(), "prior": False})
        candidates = point.candidates() if point.route == plans.ROUTE_A else [{}]
        for swept in candidates:
            settings = point.adapter.settings_document(
                point.entry, {**point.plan_entry.fixed, **swept}
            )
            wanted["reads"].update(point.adapter.reads(point.entry, settings, point.grain))
        wanted["prior"] = wanted["prior"] or point.entry.prior
    if side == TRUTH:
        return [{"corpus": name, "tier": "truth"} for name in sorted(by_corpus)]
    found = []
    for name in sorted(by_corpus):
        found.append({"corpus": name, "tier": "method", "reads": sorted(by_corpus[name]["reads"])})
        if by_corpus[name]["prior"]:
            found.append({"corpus": name, "tier": "prior"})
    return found


def describe(root, resolution):
    """The description of the run that a resolved plan asks for: its points labelled `run`
    or `rerun`, across numbered hosts. The other points are listed with why they are not run.
    Refused if nothing is left to run."""
    plan, pin = resolution.plan, resolution.pin
    running = resolution.labelled(plans.RUN, plans.RERUN)
    if not running:
        raise DescriptionRefused(
            f"{plan.path}: every point it names has landed and is reused, or cannot be run; "
            "there is nothing to describe"
        )
    image, tool = base_image.load(root)
    environments = build.of_this_host()

    def python(point):
        """The folder of the point's adapter environment, which is the same on every host:
        its root is fixed in code and its key follows from the recipe and the base image."""
        key = environments.key(point.adapter, image, tool)
        return build.fixed_root() / f"{point.adapter.name}-{key}"

    split = resolution.method_hosts == plans.SPLIT and any(
        point.route == plans.ROUTE_A for point in running
    )
    first, last = [], []
    for point in running:
        if point.route == plans.ROUTE_A:
            first += _validation_steps(point, python(point))
            last += _test_steps(point, plan, python(point))
        else:
            first += _test_steps(point, plan, python(point))
    method_hosts = [first, last] if split else [first + last]
    hosts = [
        {
            "side": METHOD,
            "environments": _environments(running, plan, METHOD),
            "inputs": _inputs(running, METHOD),
            "steps": steps,
        }
        for steps in method_hosts
    ]
    hosts.insert(
        1,
        {
            "side": TRUTH,
            "environments": _environments(running, plan, TRUTH),
            "inputs": _inputs(running, TRUTH),
            "steps": _truth_steps(running, plan),
        },
    )
    document = {
        "format": FORMAT,
        "plan": {"path": plan.path, "hash": plan.hash},
        "scenario": plan.scenario,
        "benchmark": {
            "version": pin.version,
            "commit": pin.commit,
            "dataset": pin.dataset,
            "dataset_revision": pin.dataset_revision,
        },
        "waits": {
            "longest_minutes": plan.longest_wait_minutes,
            "poll_seconds": plan.poll_seconds,
        },
        "points": {point.name: _point(point, plan) for point in running},
        "not_run": [
            {"point": point.name, "label": point.label, "reason": point.reason}
            for point in resolution.points
            if point not in running
        ],
        "hosts": [{"host": number, **host} for number, host in enumerate(hosts, 1)],
    }
    return check(document)


def host_of(document, number):
    """One host's part of a description."""
    for host in document["hosts"]:
        if host["host"] == number:
            return host
    raise DescriptionRefused(
        f"the description has no host {number}; it has "
        f"{[host['host'] for host in document['hosts']]}"
    )


def check(document):
    """Refuse a description that is not one, that names a location or a private identifier,
    or that breaks the host rule: for one corpus, a host that runs a method reads no truth,
    and a host that reads truth runs no method, in either order. The step that would break it
    is named."""
    if not isinstance(document, dict) or sorted(document) != sorted(FIELDS):
        raise DescriptionRefused("this is not a run's description: its fields are not the format's")
    if document["format"] != FORMAT:
        raise DescriptionRefused(f"the description states format {document['format']!r}")
    for name, point in sorted(document["points"].items()):
        supersedes = point.get("supersedes")
        if not isinstance(supersedes, dict) or sorted(supersedes) != ["test", "val"]:
            raise DescriptionRefused(
                f"{name}: supersedes does not name, for each split, the entry a re-run's "
                "entry there supersedes"
            )
    hosts = document["hosts"]
    if [host.get("host") for host in hosts] != list(range(1, len(hosts) + 1)):
        raise DescriptionRefused("the description's hosts are not numbered from 1")
    seen = set()
    for host in hosts:
        where = f"host {host['host']}"
        if host["side"] not in (METHOD, TRUTH):
            raise DescriptionRefused(f"{where}: side is neither {METHOD!r} nor {TRUTH!r}")
        ran_method, read_truth = {}, {}
        for step in host["steps"]:
            name, corpus = step["step"], step["corpus"]
            if step["kind"] not in KINDS:
                raise DescriptionRefused(f"{where}: step {name} is of no known kind")
            if name in seen:
                raise DescriptionRefused(f"{where}: a second step is called {name}")
            seen.add(name)
            if step["kind"] == PREDICT:
                if corpus in read_truth:
                    raise DescriptionRefused(
                        f"{where}: step {name} runs a method for {corpus} on a host where "
                        f"step {read_truth[corpus]} reads its truth; for one corpus a host "
                        "runs methods or holds truth, never both"
                    )
                ran_method.setdefault(corpus, name)
            if step["reads_truth"]:
                if corpus in ran_method:
                    raise DescriptionRefused(
                        f"{where}: step {name} reads truth for {corpus} on a host where step "
                        f"{ran_method[corpus]} runs a method for it; for one corpus a host "
                        "runs methods or holds truth, never both"
                    )
                read_truth.setdefault(corpus, name)
        if host["side"] == METHOD and read_truth:
            raise DescriptionRefused(
                f"{where}: a method host, with a step that reads truth ({min(read_truth.values())})"
            )
        if host["side"] == TRUTH and ran_method:
            raise DescriptionRefused(
                f"{where}: a truth host, with a step that runs a method ({min(ran_method.values())})"
            )
    text = canon.canonical_text(document)
    private = hygiene.identifier_offences(text)
    if private:
        raise DescriptionRefused(
            f"the description holds a private identifier: {private[0][1]} ({private[0][2]!r})"
        )
    if "://" in text:
        raise DescriptionRefused(
            "the description names a location; it names no host, account or storage location"
        )
    return document
