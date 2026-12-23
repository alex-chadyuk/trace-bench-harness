# The barrier

No algorithm ever reads a truth file. This page says how the harness keeps that, and what it
does not claim.

## A host runs methods or holds truth

A host is one machine. For a given corpus it either runs methods or holds truth, never both
and in neither order. Containers on one machine are not separate hosts.

Two kinds of mark make the rule checkable. A host is marked as **holding truth** for a corpus
before any of that truth is fetched to it, and as **having run a method** for a corpus when
its first method process is about to start. Neither mark is ever removed, and the harness has
no command and no function that removes one.

The marks live in one machine-wide folder: `/var/lib/tbharness/marks` on Linux, and
`tbharness/marks` under the shared users folder on macOS. The folder is outside every
checkout and every cache, so deleting either leaves the marks, and it is never given to a
container. Its path is fixed in code: no argument and no environment variable moves it. An
administrator creates it once per machine; the harness never does, because a folder that came
back empty would be a host with no marks.

```
sudo install -d -o <the harness's user> -m 0755 /var/lib/tbharness/marks /opt/tbharness/envs
tbh host marks                                   # this host's identifier and its marks
tbh host declare-truth --corpus <dataset>:instances/<rung>/<variant>/seed=<k>
```

A corpus is named by its dataset and its path, so a mark covers every revision of the dataset
and both grains. `tbh host declare-truth` is for a machine that already holds truth the
harness did not fetch, such as a laptop that has scored a corpus.

The same folder holds a random host identifier, written once. A step's manifest carries it in
place of a host name, and a result is refused at landing if a method step and a truth-reading
step of one corpus name the same host.

The harness refuses in three places:

- **Describing a run.** `tbh describe` assigns a planned run's steps to numbered hosts, and a
  description that puts a method step and a truth-reading step of one corpus on one host, in
  either order, is refused, naming the step. The check is made again on every description a
  host is asked to carry out ([the chain](chain.md)).
- **Launching a method.** Under the marks folder's lock: refuse a host that holds truth for
  the corpus; run the preflight (below); mark the host as having run a method; start the
  process. A failed preflight sets no mark.
- **Fetching truth.** `tbh fetch truth` is the only door to a truth file. Under the same lock:
  refuse a host that has run a method for the corpus; otherwise set the mark, flush it to
  disk, and only then ask for the first file.

## Fetching a corpus

```
tbh fetch method --root . --benchmark 0.3.0 --rung xs --variant latent --seed 0 \
    --cache <folder> --reads views/end-request
tbh fetch prior  --root . --benchmark 0.3.0 --rung xs --variant latent --seed 0 --cache <folder>
tbh fetch truth  --root . --benchmark 0.3.0 --rung xs --variant latent --seed 0 --cache <folder>
```

The **method tier** is the files an adapter's entry declares it reads, with the corpus
manifest and its completion marker. The manifest is not truth: the harness fetches it to check
the size and hash of every other file, and it never enters a method's inputs folder. It is
fetched first and alone, and a declared path that it does not flag as method-readable is
refused before anything else is asked for. The **prior tier** is the two
deployment-topology files, for entries whose information class is given the prior; fetching
them marks nothing. **Truth** is everything else.

A method's inputs folder is then built by explicit file list. Each corpus file is named twice
before it is copied: by the corpus manifest's flag, and by the benchmark's own rule, asked of
the scoring environment. The two must agree.

## Five protections for every method process

Every adapter's program runs as a separate process in a container, and there is one level of
isolation: an adapter's declaration has no field that asks for less.

| Protection | How |
|---|---|
| No network access | The container has a loopback interface only. The address that hands a cloud instance its credentials is unreachable too. No socket or named pipe is visible in it: those reach a process of the host whatever the network setting |
| No credentials | None of the host's environment is passed on: the process has a short, fixed list of variables. No home folder, token file or runtime socket is mounted |
| Read-only inputs | The inputs folder, the settings file, the adapter's code and its environment are mounted read-only |
| One writable folder | The root filesystem is read-only. One folder is writable; the process's home, its temporary folder and its shared memory are sub-folders of it. Nothing is memory-backed, no message queue can be made, and no device of the host is mounted so that it can be opened |
| Nothing else readable | The container sees a pinned public base image and the mounts above. The harness's checkout, the record, the cache, the marks and every other host path are not there |

The process runs as the harness's own unprivileged user, with every capability dropped, no
new privileges, a process limit, a hard memory cap, and a time cap after which the harness
stops it. The base image is pinned by digest in `isolation/base-image.toml`. It has an
account of its own (uid 1000, with a home folder and a list of groups), and a host's user may
have the same uid. A container is always started as `<uid>:<gid>`, two numbers: the process is
then in that one group and no other, whatever the image lists, and the image's home folder is
part of the read-only root filesystem.

**A host that cannot give all five is refused.** Each launch is create, inspect, start:

1. After creating the container the harness reads its configuration back from the runtime and
   compares it, field by field, with what it asked for. A runtime that dropped a flag, or
   added a mount or a variable, is refused here, naming the protection.
2. It then runs a preflight in a container made from the same description, in which the
   command is a script run by the base image's own shell. The script tries what a cheating
   method would try: to reach a public address, the instance metadata address and a name
   server; to find a credential or the runtime's socket; to write to each read-only mount and
   anywhere else; to find a socket, a named pipe, or a mounted device that can be opened; to
   read a sentinel file the harness has just planted in its checkout, the home folder, the
   marks folder and the cache. Writing to the one folder must work, and what is written must
   arrive in the host folder that was asked for.

The second step is not a repeat of the first. A runtime can add to a container things its
configuration does not show, and what a graphics device brings with it is added that way (see
below). The read-back cannot see them. The script can.

There is no flag, variable or parameter that skips either step, and a test asserts it.

```
tbh host check --root . --device none --work <new folder> \
    --memory-gib 1 --processes 256 --seconds 300 --threads 1
```

runs the preflight on its own and prints the container's configuration and what was seen from
inside. With `--device gpu` the graphics device must be visible too. On a host that does not
give a protection it prints every fault and what the process saw, its mount table included,
and then refuses. Containers need Docker on Linux; on any other system a launch is refused,
and no method runs there.

### A host with a graphics device

Docker gives a container its graphics device through the NVIDIA container toolkit's device
specification, a file the toolkit generates on the host. With the device, that specification
can also bring into the container things that are not the device. Seen with toolkit 1.20.2:

| What | Why it is refused |
|---|---|
| A small memory-backed filesystem under `/run/nvidia-ctk-hook/`, made by the hook `disable-device-node-modification` | A file can be created in it: a second writable place, and a memory-backed one |
| The socket of the host's driver daemon, `/run/nvidia-persistenced/socket` | A process in a container with no network connected through it to the daemon on the host |
| A marker, `/run/nvidia-container-devices/void` | Not refused: a device node on a mount that forbids opening it. The toolkit release after 1.20.2 no longer adds it |

Whether the socket is there depends on what was running when the specification was generated,
so one boot of a host may have it and the next not. The harness checks every launch.

A host is made fit by its administrator, in the toolkit's own settings, and the harness then
finds nothing to refuse:

```
# leave the hook out of every specification the toolkit generates from now on
echo 'NVIDIA_CTK_CDI_GENERATE_DISABLED_HOOKS=disable-device-node-modification' \
    | sudo tee -a /etc/nvidia-container-toolkit/nvidia-cdi-refresh.env
sudo systemctl restart nvidia-cdi-refresh.service
# then keep the specification as it is, and take the daemon's socket out of it
sudo systemctl disable --now nvidia-cdi-refresh.path nvidia-cdi-refresh.service
#   remove the mount whose containerPath ends in /nvidia-persistenced/socket
#   from /var/run/cdi/nvidia.yaml
tbh host check --root . --device gpu --work <new folder> ...
```

With that done, a container with the device has the same writable places as one without, and
everything the toolkit mounts is read-only. No setting of the harness stands in for it.

## The output folder is data

After the process exits, the harness checks that its inputs are unchanged, then walks its
output folder without following any link. A symbolic link, a hard-linked file, a device, a
folder or a file the scenario does not declare refuses the step. What remains is hashed and
sent on; nothing in it is ever imported, unpickled or executed by the harness.

## Adapter environments

```
tbh env build --root . --adapter floor --memory-gib 6 --processes 4096 --minutes 30
```

An adapter's environment is built by its own tracked recipe (`<recipe folder>/build.sh
<prefix>`), inside a build container: the same base image, with the network, without
credentials, and with one writable folder, the environment's own. The harness adds a pinned
`micromamba` and a public certificate bundle. The environment lands under
`/opt/tbharness/envs/<adapter>-<key>/`, where the key is a hash of the recipe, the base image
and the build tool, and is mounted read-only into the method container at the same path.
The build tool enters the key by the hash of its content and not by the address it is
fetched from. The harness refuses a file that does not have the pinned hash, whatever
serves it: when a release was regenerated under its tag and the pinned address served other
bytes, the owner had the address changed to a release that still serves the pinned ones
(2026-12-23), and no key changed.

Its lock is the list of distributions its own interpreter reports. The lock is kept under
`record/_env/`, named by content hash, and every step's manifest names its environment by
that hash.

A build container has the network, and on a cloud instance that includes the address that
hands out the instance's credentials unless the instance limits that service to one network
hop. The build asks that address for a token first, from a container, and refuses the host if
it is given one. `tbh host check` makes the same check.

## An adapter

An adapter is a folder under `adapters/`: a declaration (`adapter.toml`), a program, and an
environment recipe. The program is run as

```
<environment's python> <program> --stage train|predict --entry <roster entry> \
    --grain <grain> --split <split> --seed <the corpus's seed> \
    --inputs DIR --settings FILE --out DIR
```

The grain, the split and the seed are told to the program by the harness. They are not
settings: the grain is a condition of the result, and the split and the seed are coordinates.
The seed is always the seed of the corpus the step reads, and a method that draws random
numbers draws them from it, so that a result's seed means one thing for every algorithm.
The grain is the grain of the view the step is given. For a read that is the entry's grain.
A train stage whose model is read by entries of both grains is given the grain of the view
the adapter's declaration names for that model, which changes only with the adapter's
version.

The settings file holds the adapter's declared settings and nothing else: no cut, no hash and
no reference to validation. An adapter that emits scores writes them uncut; the harness
applies the cut in the score step. The two floors (`adapters/floor/`) are the first adapters.

What a process writes is fixed by its scenario (`src/tbharness/scenarios/`): for structure
discovery, `scores.json` from an entry that emits scores and `prediction.json` from one that
emits a graph. A step's manifest names each file by the scored object it holds.

## What this does not claim

The marks are a check on procedure, not proof. The machine's administrator can delete them,
truth copied to a host by hand leaves no mark, and a rebuilt machine starts with none. What
covers that is the host identifier compared at landing, and running every method step for the
record on a freshly built machine.

An environment build runs third-party install code with the network. The build container
keeps credentials out of its reach; a recipe that fetched a public truth file into the
environment would be stopped only by review and by the pinned commit, as for an adapter that
carried the answer in its own code.
