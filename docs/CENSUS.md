# Acceptance census protocol

An acceptance census produces the headline number "rubash against GNU bash": the
median, over the acceptance corpus, of rubash time divided by GNU time per case.
Below 1.0 means rubash is faster.

## Rule: pin master HEAD and record the rev

Every acceptance census runs shellbench `master` HEAD as it is when the run
starts, and records the full rev in `meta.txt`.

1. Fetch and check out master HEAD right before the run. Do not reuse an older
   checkout, even if its case list looks the same.
2. Run with no local changes.
3. Write the lines below to `meta.txt` before the first case is timed.
4. If master moves during the run, finish on the rev you started with.
5. A result without a recorded rev is not an acceptance result.
6. Copy the `command:` line from the command that really ran, with every
   option. The selection must be readable from it.

```sh
git clone https://github.com/unixwin/shellbench && cd shellbench
{
  python3 tools/acceptance_corpus.py       # shellbench_rev, case count, fingerprint
  echo "started: $(date -u +%FT%TZ)"
  echo "subject: rubash <full commit>, <build profile>"
  echo "reference: GNU bash 5.3.20, <where the binary came from>"
  echo "command: <the exact command line of the run>"
} >../meta.txt
```

`acceptance_corpus.py` prints `(modified)` after the rev if the checkout has
local changes or untracked files, so keep `meta.txt` and the results outside
the checkout, as above.

## From suite list to per-case numbers

### 1. Suite list

`cases/__init__.py` builds one list, `CASES`, from the hand-written modules in
`cases/` and the generators in `generators/`. `benchsuite.cli.load_cases()`
returns it and stops on a duplicate id. The generators use no randomness, so a
rev always gives the same list.

### 2. Selection: the id prefix `hotloop.`

The acceptance corpus is every case whose **id starts with `hotloop.`**: 1771
cases, of which 1760 are loops and 11 are fixed scripts.

| selection | cases |
|---|---:|
| `--select tools/panels/acceptance.txt` | **1771** |
| `--filter '^hotloop\.'` | **1771** |
| `--category hotloop` | 3523 |

Use `--select`. On a rev that does not have it, such as `815d1de3`, use
`--filter '^hotloop\.'`. Both give the fingerprint in the table at the end.

`--category hotloop` is the wrong selection. It adds 1752 cases with the ids
`exp2_*`, `misc2_*`, `glob2_*`, `jobs2_*` and `data2_*`, which are in the same
category but have never been part of the 1771.

`--category hotloop --limit 1771` also gives the corpus today, but only because
these cases happen to come first in the category. Do not use it.

```sh
python3 tools/acceptance_corpus.py --ids     # the 1771 ids
```

`tests/test_acceptance_corpus.py` fails if the count or the fingerprint changes.
The fingerprint covers each case's script text, fixtures, environment,
iteration count, limit and expected result, so it also catches an edit that
leaves the ids alone.

### 3. Runner

`bench.py run` handles each selected case as follows:

1. Write the fixtures and the script into a fresh directory.
2. Run once, untimed, and check exit status and output. A wrong run is
   `verify-failed` and gets no time.
3. Loop cases: run once more and raise the iteration count towards 200 ms per
   repetition, separately for each shell.
4. One warm-up, then 5 timed repetitions. With two `--shell` options the shells
   alternate and take turns going first.
5. Report the median wall time divided by the iteration count (`ns_per_op`).

### 4. Score

`bench.py gap` divides the two `ns_per_op` values for each case that is `ok` on
both sides, and prints how many cases could not be compared. Always quote that
number next to the median: a missing case is not a win. `gap` prints one median
per category; with only `hotloop.*` cases selected, that is the census median.

```sh
python3 bench.py run --shell RUBASH --shell GNU --name rubash --name gnu \
    --select tools/panels/acceptance.txt --out ../out
python3 bench.py gap ../out/<stamp>-rubash.json ../out/<stamp>-gnu.json
```

Check that each result file holds exactly the acceptance corpus. This prints
nothing but `corpus ok`:

```sh
diff <(python3 tools/acceptance_corpus.py --ids) <(python3 -c '
import json, sys
for i in sorted(r["id"] for r in json.load(open(sys.argv[1]))["results"]): print(i)
' ../out/<stamp>-rubash.json) && echo "corpus ok"
```

## The Colab run: what is confirmed and what is not

The Colab notebook is not in this repository and was not available when this
was written. What follows comes from the suite at the rev that run recorded.

**Confirmed**

- The census of 2026-12-29 recorded shellbench `815d1de3`, not master HEAD.
- At that rev, the id prefix `hotloop.` gives exactly 1771 cases, the size of
  the census. No single category, nor the category `hotloop`, gives that number.
- All 1771 cases are the same at `815d1de3` and at master `38cf094a`, including
  script text, fixtures and settings. The yardstick did not move.
- Its `meta.txt` gives the command as `bench.py run --category hotloop`. At
  `815d1de3` that command runs 3523 cases, so the line cannot be the whole
  story. Three things would explain the 1771:
  - the run also had `--filter '^hotloop\.'`, and the line left it out;
  - the run also had `--limit 1771`, which picks the same cases at that rev;
  - all 3523 cases ran, and the results were cut down to the prefix afterwards.

**Not confirmed: needs the notebook**

- [ ] Which of the three explanations above is true. It cannot have used
      `--select`, which `815d1de3` did not have.
- [ ] Whether it times cases with `bench.py run` or with its own loop.
- [ ] Repetitions, warm-up, and whether the two shells alternate. At `815d1de3`
      `bench.py run` takes one shell per run, so it cannot alternate them.
- [ ] Which figure goes into the ratio: wall or CPU time, with or without
      start-up cost.
- [ ] How cases that fail or time out are counted.

Until these are settled, the steps above reproduce the corpus of that run, but
not necessarily its median. Committing the notebook or its script to `tools/`
would settle all five.

## Corpus history

| from | last checked at | cases | fingerprint |
|---|---|---:|---|
| `815d1de3` (2026-11-10) | `38cf094a` (2026-12-30) | 1771 | `089f59e3ddfd6b859d2df963c820e692b0fd4b9b70720c45213743a18d6df04c` |

Add a row whenever an acceptance case is added, removed or edited. Medians from
different rows cannot be compared.
