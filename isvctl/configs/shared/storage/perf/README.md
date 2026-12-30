# Storage Performance

The storage suite's Performance group runs an IO benchmark sweep against an
existing claim on a high-speed filesystem mounted in a Kubernetes cluster, and
checks that the sweep ran to completion, released everything it held, and
reported real write and read numbers. The benchmark is
[storage-scale-test](https://github.com/NVIDIA/storage-scale-test) (elbencho on
Kubernetes); the shared steps in `isvctl/configs/shared/storage/perf/` drive it,
so a provider only names the claim and the nodes to use.

The one-off sweep has no performance bar of its own: a provider sets its own floors (see
[Floors](#floors)). A pass means the sweep ran, reported numbers and met them; with no
floors set it only reports the measured numbers. The [acceptance run](#acceptance-run)
checks targets you set from your performance requirements.

## Running it

```bash
make vendor                                            # once: pinned test tools, incl. storage-scale-test, into isvtest/vendor/
export KUBECONFIG=/path/to/kubeconfig                  # the cluster to test (see The cluster)
export STORAGE_PERF_CLAIM=storage-perf/perf-claim      # required: an existing claim, as namespace/claim
export STORAGE_PERF_NODE_SELECTOR=storage-test=true    # required: the nodes that run the benchmark
uv run isvctl test run \
    -f isvctl/configs/providers/my-isv/config/storage.yaml \
    -f isvctl/configs/providers/my-isv/config/overlays/storage-perf.yaml \
    --capability kubernetes --label performance
```

- The overlay replaces the storage config's step list, so this run does only the
  performance sweep. Run the plain storage config separately for the functional
  checks.
- The claim must be Bound, ReadWriteMany and Filesystem-mode (`kubectl get pvc -n
  <namespace> <claim> -o jsonpath='{.status.phase} {.spec.accessModes} {.spec.volumeMode}'`
  prints `Bound ["ReadWriteMany"] Filesystem`), and mountable on
  every selected node. The sweep writes only under `scale-test/` inside it, as
  UID/GID 2000. Create that directory before the first run, writable by them:
  storage-scale-test does not create it, and a missing one fails setup: preflight's
  `validate_env.sh` reports `TEST_DIRS root <claim name>:scale-test does not exist: create
  scale-test on claim <claim name>, readable and writable by UID:GID 2000:2000`. For example, from
  a short-lived Pod that mounts the claim: `mkdir -p <mount>/scale-test && chmod 0777
  <mount>/scale-test`.
- `setup_cluster` is `scripts/k8s/setup.sh`: it inventories the cluster kubectl
  points at and creates nothing. Check kubectl's context before you start (see
  [The cluster](#the-cluster)).
- Always select `--label performance`. Labels choose checks, not steps, but
  without the label the suite's live Kubernetes checks would also run, and some of
  them create claims.
- Needed locally, as storage-scale-test requires them: bash 4.4+, kubectl,
  `flock`, GNU `tar` and GNU `timeout`, and `sha256sum` or `shasum` (and `jq` for the
  picks example in [Selection](#selection)). On Linux these
  are usually present; on macOS run `brew install bash coreutils gnu-tar flock` and
  put Homebrew's bash first on `PATH`. Its reports need Python 3.12+, which `uv`
  already provides. Elbencho itself runs in the benchmark Pods from the image the
  release pins.
- `STORAGE_SCALE_TEST_BASE=/path/to/checkout` uses another storage-scale-test tree
  (v2.1.0 or later). isvctl writes that tree's `env.sh`, so dedicate the tree to
  isvctl.
- `make clean-vendor` removes the vendored tools (`make clean` leaves them), and
  `make vendor` downloads them again. `make vendor` also checks the release with its own
  `lib/project_version.sh` (every file against its `SOURCE_SHA256`) and prepares the Python
  environment its report extractor uses.

## What runs

The sweep runs in-cluster: storage-scale-test only submits it, `--status` reports
its progress, and `--collect` copies the results back and releases what it holds
(the claim's Lease, the coordinator Job, the worker DaemonSet and its network
policies). `run_storage_test` does all three synchronously, so one step covers the
sweep from submit to release.

| Phase | Step | Does |
|---|---|---|
| setup | `setup_cluster` | Provider: inventories the cluster; may also report its kubeconfig and the claim and nodes to use (`storage_perf`) |
| setup | `preflight_storage_test` | Checks the inputs (with this overlay's sweep settings, as the run step does; plus any `--require-target`), counts the nodes the selector matches (`node_count`; `node_counts` is every count from 1 to it, or 8 counts spread from 1 to it above 8 nodes), then runs `validate_env.sh`. A failure skips the test phase; teardown still runs |
| test | `run_storage_test` | Submits the sweep, waits for it, collects it |
| test | `evaluate_storage_test` | Reads the results and compares them with the floors |
| teardown | `release_storage_test` | Releases every sweep under the results root that still holds cluster resources |
| teardown | `teardown_cluster` | Provider: removes what setup created (nothing, as shipped) |

Three checks: the preflight, the sweep test with a subtest per stage, and a teardown
check that the sweep was released, which happens in teardown, a later phase.

| Check | Test ID | Step | Passes when |
|---|---|---|---|
| `StoragePerfPreflightCheck` | `N/A` (before the sweep) | `preflight_storage_test` | `validate_env.sh` passed: each claim is Bound, the selector matches Ready nodes, and a short validation Job could pull the image and write, read and remove on the claim's test directory as the workload's UID/GID. On failure it reports the bad inputs, that no node matches the selector, or `validate_env.sh`'s errors |
| `StoragePerfSweepCheck` | `HSS02-02` | `evaluate_storage_test` | All four subtests pass: `sweep_completed` (the run step finished the sweep with state `SUCCESS`), `results_present` (`batch_outcome.complete` is true, with write and read MB/s and IOPS above 0), `bandwidth_meets_min` (`storage_perf_min_mbps`) and `iops_meets_min` (`storage_perf_min_iops`). A floor of `0` is no floor: that subtest passes and only reports the measured numbers |
| `StoragePerfSweepReleasedCheck` | `N/A` (teardown) | `release_storage_test` | No sweep still holds cluster resources |

Each subtest carries `evaluate_storage_test`'s message for it, with the measured
numbers, each as a percent of its floor: for example `bandwidth_meets_min: write 7000.0 MB/s
= 140 % of floor 5000.0 MB/s, read 7500.0 MB/s = 150 % of floor 5000.0 MB/s`, or, below a
floor, `below floor: write 7000.0 MB/s = 70 % of floor 10000.0 MB/s`.
With no floor the subtest passes and only reports the numbers: `no floor set
(storage_perf_min_mbps); write 7000.0 MB/s, read 7500.0 MB/s`. The
check's own message repeats the headline (`Sweep completed; 2 executions complete:
write ... MB/s, ... IOPS, ... ms p50 latency; read ...`). The full numbers are in the
sweep directory's `report.txt` and `results.json` (a batch's `results.json` is under
`reports/`, and each group's `report.txt` under `reports/groups/<id>/`). On a failure the summary names the
failed subtests and why.

`HSS02-02`, defined in `docs/test-plan.yaml`, covers part of the High-Speed Storage
requirement HSS02 (performance: bandwidth and IOPS) in
[Requirements for AI Clouds](../../../../../docs/references/requirements-for-ai-clouds-v2.4.md#high-speed-storage-service-requirements).
The release check is cleanup, not a requirement.

A step that exits 0 has its JSON output validated against a schema in
`isvctl/src/isvctl/config/output_schemas.py` (`storage_perf_preflight`, `_run`,
`_evaluate`, `_release`). A failing step (non-zero exit) is not validated: isvctl reports the
`error` from its JSON as it is.

## The cluster

Every step, and storage-scale-test's own `kubectl` calls, use `KUBECONFIG`, or
kubectl's current context when it is unset, so make sure `KUBECONFIG` and its current
context point at the cluster to test. Run `--phase teardown` with the same kubeconfig and context as the
run, and do not switch context while a run is going. To keep a whole run on one
cluster, point `KUBECONFIG` at a file for that cluster. storage-scale-test also
checks that each lifecycle command reaches the cluster its sweep runs on. A
provider that creates its cluster replaces `setup_cluster` and reports that
cluster's `kubeconfig_path`, which the run and teardown steps then use.

A results root belongs to one cluster. Teardown checks every sweep under it
against the current cluster, so a sweep that ran on another cluster and was not
collected reads as unreleased there, and teardown reports `released: false` on every
run until it is moved out. Run each cluster from its own directory: point `uv run` at the checkout
and give the configs by absolute path, so `_output/` lands in that directory:

```bash
mkdir -p ~/perf-runs/my-cluster && cd ~/perf-runs/my-cluster
uv run --project /path/to/ai-cloud-validation isvctl test run \
    -f /path/to/ai-cloud-validation/isvctl/configs/providers/my-isv/config/storage.yaml \
    -f /path/to/ai-cloud-validation/isvctl/configs/providers/my-isv/config/overlays/storage-perf.yaml \
    --capability kubernetes --label performance
```

These directories still share the checkout's vendored storage-scale-test: each run
writes its `env.sh` and holds its lock while it submits, so runs from several directories
take turns submitting (see [Locks and unreleased sweeps](#locks-and-unreleased-sweeps)). To
give a directory its own copy, set `STORAGE_SCALE_TEST_BASE` (see [Running it](#running-it)).

## Settings

Set these in your provider config's `tests.settings`, or per run with
`--set tests.settings.<name>=<value>`. An empty value means the same as an unset
variable for the claim, the node selector, the floors and `storage_perf_groups`; any
other setting needs a value (an empty `storage_perf_wait_timeout_s`, for example, fails
with `--wait-timeout is None; it must be auto or a number of seconds from 1 to 43200`).

| Setting | Default | Meaning |
|---|---|---|
| `storage_perf_claim` | `$STORAGE_PERF_CLAIM` | Required. The existing claim to test, as `namespace/claim` |
| `storage_perf_node_selector` | `$STORAGE_PERF_NODE_SELECTOR` | Required. Labels of the nodes that run the benchmark, e.g. `storage-test=true`. Several labels are comma-separated and a node needs all of them, as in `kubectl get nodes -l`: `pool=bench,tier=fast` |
| `storage_perf_nodes` | `1` | Node counts to sweep (storage-scale-test `--nodes` syntax, e.g. `1,2`) |
| `storage_perf_io_sizes` | `r4K,1M` | IO sizes; an `r` prefix means random IO. No `WRITE,READ` pairs: storage-scale-test v2.1.0 cannot collect them on Kubernetes |
| `storage_perf_threads` | `1` | Threads per node |
| `storage_perf_iodepth` | `1` | IO depths |
| `storage_perf_duration_s` | `10` | Seconds per write and read phase |
| `storage_perf_wait_timeout_s` | `auto` | How long `run_storage_test` waits for the sweep: `auto` or seconds, at most 12 h; see [Time limits](#time-limits) |
| `storage_perf_live_interval_ms` | `1000` | elbencho's live statistics interval; its per-interval CSVs feed storage-scale-test's own reports and are what grows a collect |
| `storage_perf_min_mbps`, `storage_perf_min_iops` | `0` | Floors; `0` (or empty) is no floor: that subtest only reports the measured numbers |
| `storage_perf_groups` | empty | Several workloads in one run, as a storage-scale-test batch; see [Batches](#batches). Empty runs one sweep from the settings above |

These settings were named `perf_*` (`perf_min_mbps`, say) before. In this overlay the
old names still work: an old name that is set wins over its `storage_perf_*` setting. The
acceptance overlay reads only the `storage_perf_*` names. Rename them in
your configs; the old names will be removed.

storage-scale-test checks these values itself before it touches the cluster; a bad
one is rejected (`NOT_SUBMITTED`) with its errors, which name its own variables
(`ELBENCHO_SCALE_THREAD_LIST` for `storage_perf_threads`, say).

A provider whose `setup_cluster` discovers the claim and nodes from its own APIs
reports them in a `storage_perf` block (`claim` as `namespace/claim`,
`node_selector`); a value reported there wins over the setting. Without a claim or
node selector from either, `preflight_storage_test` fails setup in seconds. It also
rejects this overlay's sweep and groups as the run step would (the acceptance overlay's
sections are checked by their run steps). An overlay that needs targets passes
each as `--require-target name=value`; this one passes none (the
[acceptance overlay](#acceptance-run) passes eight).

The defaults are a smoke run: one node, two IO sizes, 10 s per phase. It proves
the sweep runs and reports real numbers, not sustained performance. For longer
sweeps, storage-scale-test's
[BENCHMARK_RECIPES_FILESYSTEM.md](https://github.com/NVIDIA/storage-scale-test/blob/v2.1.0/BENCHMARK_RECIPES_FILESYSTEM.md)
has ready-made shapes, starting with its quick validation recipe.

### Batches

`storage_perf_groups` runs several workloads in one run: a list of groups, each with any
of `nodes`, `io_sizes`, `threads`, `iodepth` and `duration`, and its own floors `min_mbps`
and `min_iops`. A key a group leaves
out (or sets to null) takes the `storage_perf_*` setting of the same name. Give it in the
provider config:

```yaml
tests:
  settings:
    storage_perf_groups:
      - {io_sizes: "r4K", min_iops: 1000}
      - {io_sizes: "1M", threads: "1,2", nodes: "1,2", min_mbps: 500}
```

or per run as JSON:
`--set 'tests.settings.storage_perf_groups=[{"io_sizes": "r4K"}, {"io_sizes": "1M", "threads": "2"}]'`.

`run_storage_test` writes one workload file per group and runs them as one
storage-scale-test
[prepared batch](https://github.com/NVIDIA/storage-scale-test/blob/v2.1.0/docs/FILESYSTEM_TESTING.md#prepared-filesystem-batches):
`--batch` with the first group, `--append` for each further one (1 to 20 groups),
then `--start`. The groups run one after another in one attempt on the same claim
and nodes. The batch stops at its first failed execution, so later groups do not
run; a rerun starts a new batch with every group. An unknown key, or a `duration`
or floor that is not a usable number, is rejected before anything is submitted;
storage-scale-test rejects any other bad value itself, also before it touches the
cluster.

### Floors

`evaluate_storage_test` reports a headline per operation: the best bandwidth
(MB/s, 10^6 bytes) and IOPS across the sweep's cells, and the p50 latency of the top
[selected](#selection) execution (null when none qualifies). The floor checks compare
each operation's best result with its floor, as a percent of it. `storage_perf_min_mbps`
and `storage_perf_min_iops` set the floor of both write and read; the evaluate step's
`--min-write-mbps`, `--min-read-mbps`, `--min-write-iops` and `--min-read-iops` override
it for one direction (the `storage-perf` overlay sets only the shared two). A floor of
`0` is no floor: that check passes and only reports the numbers. Set floors from your
own expectations for the sweep you configure: a small random IO size gives far higher
IOPS and far lower bandwidth than 1M.

In a batch, `storage_perf_min_mbps` and `storage_perf_min_iops` judge the best numbers across all
groups, which can come from different groups (one group's MB/s, another's IOPS).
To judge each workload on its own, give the group its own `min_mbps` or `min_iops`
(see [Batches](#batches)): the floor check then also needs that group's write and
read to meet it. The evaluate step's output reports each group's headline
under `groups`, and `results_present` summarises each group separately.

### Selection

From a complete sweep, the evaluate step picks up to two executions per direction,
across every node count: those within 2 % of the best MB/s and, when any reaches it, at
or above that direction's MB/s floor, so a pick never misses the target when another
meets it. Fewest threads x IO depth first, then lowest p50 latency. Only executions
that succeeded with complete results and a single IO size count. It reports them under
`selection`, and the top write and top read as `next_groups` (`threads`, `iodepth`,
`io_sizes`; one entry when they agree), for a later run step's `--groups`. A batch's
selection pools all its groups by MB/s. An incomplete sweep reports neither, so isvctl
skips a step that uses them.

isvctl does not print a passing step's output. The picks use the MB/s floors only, so an
IOPS target (a random section's) does not change them. To see a sweep's picks, run the evaluate
step again on its sweep directory (see [Results](#results)) with the same targets, and read
`selection` and `next_groups` from its output, for example the sequential multi-node
section's (the command assumes the checkout is the working directory):

```bash
uv run python isvctl/configs/shared/storage/perf/evaluate_storage_test.py \
    --run '{"results_dir": "_output/storage-perf/results/elbencho-<timestamp>"}' \
    --min-write-mbps=7000 --min-read-mbps=7000 | jq '{selection, next_groups}'
```

### Time limits

The deadline (`storage_perf_wait_timeout_s`) limits only how long `run_storage_test` waits
for the sweep to finish. It counts from when submit returns (a sweep's submit can take up to 600 s; a batch's
`--batch`, each `--append` and `--start` up to 600 s each), not from when the step starts:

1. The run submits the sweep and checks its status every 60 s. A check that cannot
   read the state (the cluster is out of reach, say) says nothing about the sweep,
   which runs on in-cluster, so the run just checks again; the progress log records
   each miss.
2. If the sweep finishes before the deadline, the run collects it (which releases
   its cluster resources) and reports its state.
3. If the deadline passes first, the run cancels the sweep, then collects what
   finished, and fails with `TIMEOUT`, unless the sweep finished before the cancel
   reached it. The last wait is cut short at the deadline, but a status check already
   running can take up to 300 s, so the cancel can start up to about 5 minutes late.
   If the cancel or collect fails (the cluster is still out of reach, say), the run says so and
   the teardown step tries again.

`auto` (the default) sizes the deadline from the sweep's cells and phase duration:
twice the estimate, at least 900 s and at most 12 h. A sweep `auto` cannot fit in
12 h is rejected (`NOT_SUBMITTED`). A number waits that many seconds, up to 12 h. A
status error that persists (for example after the claim was replaced) also just
waits out the deadline.

The steps have no isvctl `timeout`; each storage-scale-test call has its own limit:
300 s for a status check, 600 s for submit and for each cancel (up to 3), and 3900 s
for each collect (up to 2), each confirmed by a status check. A batch submits with one
600 s call per group plus one to start it. A step that writes `env.sh` also waits up
to about 3.5 h for another run's submitting calls from the same storage-scale-test
checkout (21 calls, enough for a 20-group batch). So each step has its own bound:

| Step | At most |
|---|---|
| `preflight_storage_test` | about 3.7 h: 120 s to count the nodes, the wait for the checkout, then 600 s for `validate_env.sh` |
| `run_storage_test` | the deadline, plus about 10.5 h: the wait for the checkout, then submit (3.5 h for a 20-group batch), cancel and collect |
| `evaluate_storage_test` | the report extractor's limit: 1800 s, or 2 s per cell if larger |
| `release_storage_test` | about 3.6 h for each sweep it releases, or about 4 h if its status has to be asked again (they are released one at a time) |

Set any CI job limit above the sum, or teardown can be cut short. In practice these
limits are rarely reached: storage-scale-test gives up on each kubectl call that
cannot reach the cluster after 30 s.

Each run writes a progress log to `_output/storage-perf/results/run-logs/`, one
line per estimate, submit, status check, cancel and collect. isvctl does not print
a passing step's progress, so read this file to see how a long run is doing. It
holds no credentials.

storage-scale-test collects at most 50,000 files per sweep, 8 per cell, so the run
rejects (`NOT_SUBMITTED`) a sweep of more than 5,624 cells, 10% under that limit.
It also collects at most 2 GiB; the per-interval live CSVs are what grows with a
long sweep, so raise `storage_perf_live_interval_ms` if a collect fails on size.

Use cluster credentials that stay valid for the whole sweep.

### Long runs

A multi-hour run is the same pipeline with larger settings; nothing else changes.
For example, this sweep of four cells at 900 s per phase ran for about 2 h 15 min
on one node:

```bash
export KUBECONFIG=/path/to/kubeconfig                  # the cluster to test (see The cluster)
export STORAGE_PERF_CLAIM=storage-perf/perf-claim      # required: an existing claim, as namespace/claim
export STORAGE_PERF_NODE_SELECTOR=storage-test=true    # required: the nodes that run the benchmark
uv run isvctl test run \
    -f isvctl/configs/providers/my-isv/config/storage.yaml \
    -f isvctl/configs/providers/my-isv/config/overlays/storage-perf.yaml \
    --capability kubernetes --label performance \
    --set tests.settings.storage_perf_nodes=1 \
    --set tests.settings.storage_perf_io_sizes=r4K,4K,r8K,8K \
    --set tests.settings.storage_perf_threads=63 \
    --set tests.settings.storage_perf_iodepth=1 \
    --set tests.settings.storage_perf_duration_s=900 \
    --set tests.settings.storage_perf_live_interval_ms=25
```

Its live CSVs came to about 1.25 GiB, under the 2 GiB collect limit; a 25 ms live
interval is what makes them large, so keep the default 1000 ms unless you need
that resolution. Collecting took under 2 min; `evaluate_storage_test` took about
10 min and about 400 MiB of memory on the machine running isvctl.

## Acceptance run

The `storage-perf-acceptance` overlay runs the sequential throughput and random IOPS
acceptance sections one after another, each a run step and an evaluate step, against
eight targets you set (MB/s, 10^6 bytes per second, for sequential; IOPS for random).
A requirement in GB/s is 1000 times that in MB/s: 12 GB/s is `12000`. A number given as
`12` is read as 12 MB/s. There are no defaults. Put them in a targets file and pass it
last. The values below are examples: use your own requirements.
`isvctl/configs/providers/my-isv/config/overlays/storage-perf-acceptance-targets.example.yaml`
is a commented template of the same file.

```bash
export KUBECONFIG=/path/to/kubeconfig                  # the cluster to test (see The cluster)
export STORAGE_PERF_CLAIM=storage-perf/perf-claim      # required: an existing claim, as namespace/claim
export STORAGE_PERF_NODE_SELECTOR=storage-test=true    # required: the nodes that run the benchmark
cat > my-targets.yaml <<'EOF'
tests:
  settings:
    storage_perf_multi_node_min_write_mbps: 7000
    storage_perf_multi_node_min_read_mbps: 7000
    storage_perf_sustained_min_write_mbps: 6500
    storage_perf_sustained_min_read_mbps: 6500
    storage_perf_random_single_node_min_write_iops: 50000
    storage_perf_random_single_node_min_read_iops: 50000
    storage_perf_random_multi_node_min_write_iops: 100000
    storage_perf_random_multi_node_min_read_iops: 100000
EOF
uv run isvctl test run \
    -f isvctl/configs/providers/my-isv/config/storage.yaml \
    -f isvctl/configs/providers/my-isv/config/overlays/storage-perf-acceptance.yaml \
    -f my-targets.yaml \
    --capability kubernetes --label performance
```

Or set each target on the command line instead of in a file:

```bash
export KUBECONFIG=/path/to/kubeconfig                  # the cluster to test (see The cluster)
export STORAGE_PERF_CLAIM=storage-perf/perf-claim      # required: an existing claim, as namespace/claim
export STORAGE_PERF_NODE_SELECTOR=storage-test=true    # required: the nodes that run the benchmark
uv run isvctl test run \
    -f isvctl/configs/providers/my-isv/config/storage.yaml \
    -f isvctl/configs/providers/my-isv/config/overlays/storage-perf-acceptance.yaml \
    --set tests.settings.storage_perf_multi_node_min_write_mbps=7000 \
    --set tests.settings.storage_perf_multi_node_min_read_mbps=7000 \
    --set tests.settings.storage_perf_sustained_min_write_mbps=6500 \
    --set tests.settings.storage_perf_sustained_min_read_mbps=6500 \
    --set tests.settings.storage_perf_random_single_node_min_write_iops=50000 \
    --set tests.settings.storage_perf_random_single_node_min_read_iops=50000 \
    --set tests.settings.storage_perf_random_multi_node_min_write_iops=100000 \
    --set tests.settings.storage_perf_random_multi_node_min_read_iops=100000 \
    --capability kubernetes --label performance
```

On aarch64 nodes with 64K pages, add `--set tests.settings.storage_perf_random_io_size=r64K`
to either command (see the table below). `kubectl get nodes -l <selector> -o
custom-columns=NAME:.metadata.name,ARCH:.status.nodeInfo.architecture` shows each node's
architecture, and `getconf PAGESIZE` on a node prints its page size (65536 for 64K pages).

### Acceptance settings

Set these in `tests.settings`, in the targets file or with `--set`. The eight targets
have no defaults: `preflight_storage_test` fails setup, so no section runs, while any
of them is missing or not a number above 0, and its error lists them all.

| Setting | Default | Meaning |
|---|---|---|
| `storage_perf_claim` | `$STORAGE_PERF_CLAIM` | Required. The existing claim to test, as `namespace/claim` |
| `storage_perf_node_selector` | `$STORAGE_PERF_NODE_SELECTOR` | Required. Labels of the nodes that run the benchmark, comma-separated (see [Settings](#settings)) |
| `storage_perf_multi_node_min_write_mbps` | none | Required. Sequential multi-node write target, MB/s |
| `storage_perf_multi_node_min_read_mbps` | none | Required. Sequential multi-node read target, MB/s |
| `storage_perf_sustained_min_write_mbps` | none | Required. Sustained write target, MB/s |
| `storage_perf_sustained_min_read_mbps` | none | Required. Sustained read target, MB/s |
| `storage_perf_random_single_node_min_write_iops` | none | Required. Random single-node write target, IOPS |
| `storage_perf_random_single_node_min_read_iops` | none | Required. Random single-node read target, IOPS |
| `storage_perf_random_multi_node_min_write_iops` | none | Required. Random multi-node write target, IOPS |
| `storage_perf_random_multi_node_min_read_iops` | none | Required. Random multi-node read target, IOPS |
| `storage_perf_random_io_size` | `r4K` | IO size of the random sections. Set `r64K` on aarch64 nodes with 64K pages: `r4K` can fail there at IO depth above 1 (it did on the 64K-page cluster this was tested on), and the random sections use IO depth up to 32 (1, 8 and 32 single-node; 8 and 32 multi-node) |
| `storage_perf_wait_timeout_s`, `storage_perf_live_interval_ms` | `auto`, `1000` | As in [Settings](#settings), for each run step |

The sweep shape of each section is fixed by the overlay; the other `storage_perf_*`
settings do not apply.

### Acceptance sections

The sequential sections use 1M IO; the random sections use `storage_perf_random_io_size`:

| Section | Steps | Sweep | Judged by |
|---|---|---|---|
| Single node | `run_` / `evaluate_storage_perf_sequential_single_node` | 1 node; threads 1,32,64,128,256; IO depth 1,8,32; 60 s per phase (15 cells) | Reported only, no target |
| Multi-node | `run_` / `evaluate_storage_perf_sequential_multi_node` | `node_counts` from preflight; threads 32,64,128; IO depth 8,32; 120 s per phase (6 cells per node count) | `storage_perf_multi_node_min_write_mbps` and `_read_mbps` against the best write and read across the node counts. Selects across the node counts |
| Sustained | `run_` / `evaluate_storage_perf_sequential_sustained` | The multi-node section's `next_groups` (1 or 2 groups) on all `node_count` nodes, 1800 s per phase | `storage_perf_sustained_min_write_mbps` and `_read_mbps` |
| Random single node | `run_` / `evaluate_storage_perf_random_single_node` | 1 node; threads 1,32,64,128,256; IO depth 1,8,32; 60 s per phase (15 cells) | `storage_perf_random_single_node_min_write_iops` and `_read_iops` against the best write and read |
| Random multi-node | `run_` / `evaluate_storage_perf_random_multi_node` | `node_counts` from preflight; threads 64,128,256; IO depth 8,32; 120 s per phase (6 cells per node count) | `storage_perf_random_multi_node_min_write_iops` and `_read_iops` against the best write and read across the node counts |

The random multi-node sweep (its threads and IO depth) is a proposal, still to be confirmed.

Each evaluate step has its own `StoragePerfSweepCheck` (`-sequential-single-node`,
`-sequential-multi-node`, `-sequential-sustained`, `-random-single-node`,
`-random-multi-node`). A missed target fails its check, and so
the run, but every test step continues on failure, so later sections still run and report,
unless a section leaves its sweep unreleased (see
[Locks and unreleased sweeps](#locks-and-unreleased-sweeps)). If the multi-node section yields
no selection (an incomplete sweep), the sustained run is skipped and its check fails. The
sustained section runs whatever the multi-node section selected, even when the multi-node
targets were missed.

Expect about 10 h on 8 or more nodes (8 node counts) and 2 sustained groups: the random
single-node section takes about as long as the sequential one (about 33 min), and the random
multi-node section as long as the sequential one (about 25 min per node count). Fewer nodes
give fewer node counts (one per node), each saving about 50 min. Each run step's `auto`
deadline is twice its estimate (see [Time limits](#time-limits)), so size any CI limit for
that, and use cluster credentials that stay valid for the whole run.

## Locks and unreleased sweeps

Each sweep's lifecycle lives in its own sweep directory
(`_output/storage-perf/results/elbencho-<UTC timestamp>/`, or
`filesystem-batch-<UTC timestamp>/` for a [batch](#batches)), and the teardown step
reads it with `--status`. A sweep holds nothing once it is collected
(`RESULT_COLLECTION=COMPLETE`) or rolled back (`SUBMISSION_FAILED`), or when
submit stopped before it created anything (no `kubernetes/current-attempt`). Any
other sweep, including one whose status cannot be read, is unreleased: it may
still hold the claim. `release_storage_test` releases every
unreleased sweep under the results root, not just this run's, oldest first: it cancels
one that may still be running, then collects it (unless the cancel failed). A
status it cannot read is asked again a few times before that sweep is left for a
later teardown. A collected sweep
answers from its own files; any other costs one status check against the
cluster, until you remove its directory.

storage-scale-test allows one sweep per claim at a time (a Lease on the claim).
While an earlier sweep still holds it (for example after a Ctrl-C), submit fails
with `PVC <claim> is reserved by Kubernetes attempt ...` and rolls back.
storage-scale-test suggests retrying, but a retry fails until the earlier sweep
is released, so the run step's error says so. If that sweep was left in this
results root, the teardown step (`release_storage_test`) then releases it, and
the next run goes ahead; a sweep started from another directory is that
directory's to release.

`run_storage_test` and `release_storage_test` each hold a lock in the results
root (`_output/storage-perf/results/.lock`) while they run, so a teardown never
cancels a sweep a run in the same directory is still waiting on. A run fails with
`REFUSED`, before it submits anything, if another run or teardown holds it; the
teardown step then leaves that run's sweeps alone. Run `--phase teardown` from the
run's directory: a teardown that finds no results root there reports
`no results root at <path>` and releases nothing. The lock protects the sweeps, not
the whole run: start one isvctl run per directory at a time. To run in parallel,
start each run from its own directory.

Runs from different directories may share a storage-scale-test checkout: the
launcher reads its settings from `env.sh` in the checkout root, so each run holds
the checkout's lock while it writes `env.sh` and submits (for a batch: `--batch`,
each `--append` and `--start`). It waits for another run's submit for up to the
time the largest batch could take, then fails with `REFUSED`.

## Results

Each run writes under `_output/storage-perf/` in the directory isvctl runs from:

- `results/elbencho-<UTC timestamp>/` is a sweep directory, storage-scale-test's results:
  logs, per-cell CSVs, its reports, and `results.json`, the machine-readable
  document `evaluate_storage_test` reads (see storage-scale-test's
  [MACHINE_READABLE_RESULTS.md](https://github.com/NVIDIA/storage-scale-test/blob/v2.1.0/docs/MACHINE_READABLE_RESULTS.md),
  including its jq spot checks). `evaluate_storage_test` passes `results_present`
  only when the document's own `batch_outcome.complete` is true.
- `results/filesystem-batch-<UTC timestamp>/` is a [batch](#batches) directory: one
  `groups/<id>/` per group, and the document under `reports/results.json`.
- `results/` also holds the generated target and workload files, the progress
  logs (`run-logs/`, one per run step, each naming its sweep directory on its `submit`
  or `batch` line) and the steps' lock file (`.lock`).

An acceptance run makes one sweep directory per section, in the order of the
[acceptance sections](#acceptance-run): sorted by timestamp, they are sequential
single-node, sequential multi-node, sequential sustained (a `filesystem-batch-*`),
random single-node and random multi-node, when every section submitted. A section can
make no directory (the sustained one needs the multi-node section's picks; a run step that
is `REFUSED` or rejected before submit makes none), and one whose submit failed can leave a
directory anyway. Each run step writes its own progress log under `run-logs/`, and its
`submit` or `batch` line names its sweep directory: match the logs, in time order, to the
sections.

The record of a run is `_output/junit-validation.xml`, which holds every check's
message with the measured numbers against each target, and `_output/storage-perf/results/`,
which holds the raw results each number came from. Keep both. A `--phase teardown` run
rewrites `_output/junit-validation.xml` with its own results, so copy the run's file
before a recovery teardown.

In CI, keep `_output/storage-perf/results/` as an artifact even when the job
fails, so a sweep can still be released from a copy of its sweep directory.

To evaluate a sweep that the teardown step collected (the run step was interrupted), run
the evaluate step on its sweep directory; it writes `results.json` and
`report.txt` there (for a batch, under `reports/`), and reports the headline numbers and `results_present` (the command
assumes the checkout is the working directory):

```bash
uv run python isvctl/configs/shared/storage/perf/evaluate_storage_test.py \
    --run '{"results_dir": "_output/storage-perf/results/elbencho-<timestamp>"}'
```

## When a run fails

`run_storage_test` reports storage-scale-test's own `STATE` (for example
`SUCCESS`, `FAILED`, `CANCELLED` or `SUBMISSION_FAILED`), or one of its own:
`NOT_SUBMITTED` (rejected before submit because a setting was invalid or the sweep
was too large, or submit failed), `REFUSED` (another run or teardown holds the results root's lock, or
another run is submitting from the same checkout) or `TIMEOUT` (the sweep outlived
its wait; it was cancelled and collected, or the error says what could not be done).

| What happened | What to do |
|---|---|
| The run was interrupted (Ctrl-C), so teardown never ran. The sweep keeps running in-cluster and holds the claim; isvctl does not show the interrupted step's output, so the rerun hint is the last line of the progress log | Rerun the same command with `--phase teardown`, from the same directory |
| Rejected before submit (`NOT_SUBMITTED`): a setting is invalid or the sweep is too large | Fix the setting the error names |
| Submit failed (`NOT_SUBMITTED`) because an earlier sweep holds the claim | Rerun; the teardown step has already released it if it was in this results root |
| Preflight failed with an error about `TEST_DIRS root <claim name>:scale-test` (does not exist, is not a directory, cannot be written), or submit failed (`NOT_SUBMITTED`) in phase `test-dir-access` | Check that `scale-test/` exists on the claim and is writable by UID/GID 2000. On a fresh claim (NFS especially), the first write can also outlast storage-scale-test's 30 s limit: rerun |
| Teardown reported `released: false` for uncollected sweeps that ran on another cluster | Move those sweep directories out of this results root, or run each cluster from its own directory |
| The sweep outlived its wait (`TIMEOUT`) | Raise `storage_perf_wait_timeout_s`, or shrink the sweep |
| Teardown reported `released: false`: the cluster was out of reach, or `KUBECONFIG` or the context now points at another cluster | Once the cluster answers, run `--phase teardown` with the run's kubeconfig and context |
| Teardown reported `released: false` because another run or teardown holds the results root's lock | Wait for it to finish, then run `--phase teardown` |
| The run step was `REFUSED`: another run or teardown holds the results root's lock, or another run is submitting from the same storage-scale-test checkout | Wait for it to finish and rerun. The locks are released when their process exits, so none is left behind by a crash. To run at the same time, use another directory (and `STORAGE_SCALE_TEST_BASE` for its own checkout) |
| The claim was deleted or replaced while its sweep still ran (`IDENTITY_MISMATCH`), the sweep directory was lost, or the machine that ran isvctl is gone | See [Releasing a sweep teardown cannot](#releasing-a-sweep-teardown-cannot) |

## Debugging a sweep

The launcher is `isvtest/vendor/storage-scale-test/storage-tests/fs/nv-elbencho-sweep.sh`
(or the same path under `STORAGE_SCALE_TEST_BASE`). Point the commands at the
run step's `results_dir` (its sweep directory), or the newest under
`_output/storage-perf/results/`, with `KUBECONFIG` set to the cluster the run
used.

```bash
L=isvtest/vendor/storage-scale-test/storage-tests/fs/nv-elbencho-sweep.sh
D=_output/storage-perf/results/elbencho-<timestamp>
$L --status "$D"       # STATE, NEXT_ACTION, execution counts; finishes rolling back an interrupted submit
$L --collect "$D"      # copy the results back and release the sweep's resources
$L --cancel "$D"       # stop a running sweep (collect still has to release it)
kubectl get all,leases,networkpolicies -A -l app.kubernetes.io/name=storage-scale-test
```

- Release a sweep only with `--collect` (or `--phase teardown`). Do not delete its
  Job, DaemonSet, Lease or network policies by hand: storage-scale-test journals
  what it creates and expects to remove it itself. For the exceptions, see
  [Releasing a sweep teardown cannot](#releasing-a-sweep-teardown-cannot).
- The run step's `error` names the first failed execution and its log, and, when the
  sweep still holds resources, the command to release it.

Links to storage-scale-test's docs are to the pinned release
(`STORAGE_SCALE_TEST_VERSION` in the Makefile). It documents the rest: what
`NEXT_ACTION` asks for, lock refusals and the diagnostics a failed command leaves
in the sweep directory, in
[FILESYSTEM_TESTING.md](https://github.com/NVIDIA/storage-scale-test/blob/v2.1.0/docs/FILESYSTEM_TESTING.md#kubernetes-access-and-troubleshooting),
and every lifecycle state in
[KUBERNETES_ELBENCHO_LIFECYCLE.md](https://github.com/NVIDIA/storage-scale-test/blob/v2.1.0/docs/KUBERNETES_ELBENCHO_LIFECYCLE.md).

### Releasing a sweep teardown cannot

storage-scale-test releases a sweep only from its sweep directory, on the claim it
started on. From any machine with the cluster's kubeconfig, run `--status`,
`--cancel` (until it stops) and `--collect` on a copy of the sweep directory. With
no copy left, or with the claim gone, remove what the sweep holds by hand (the
`kubectl get` above lists it), then remove its sweep directory.
