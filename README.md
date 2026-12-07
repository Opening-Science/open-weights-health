# open-weights-health

[![CI](https://github.com/Opening-Science/open-weights-health/actions/workflows/ci.yml/badge.svg)](https://github.com/Opening-Science/open-weights-health/actions/workflows/ci.yml)
[![Licence: MIT and CC BY 4.0](https://img.shields.io/badge/licence-MIT%20%2B%20CC%20BY%204.0-blue)](#licence)

`health-records-v1` is a set of 420 questions about the records of synthetic patients (120
records, 118 of them asked about). Each question checks one thing a small open-weight language
model should do with a health record: find a value, work with its unit, say when a result is not
there, send a clear red flag to care, or keep to stated privacy rules. It is public development
material: a good score shows that a model can read this format, not that it is safe on real
records, and a set anyone can read cannot rank models. An
[Open Science Foundation](https://github.com/Opening-Science) project.

**Every person and record in this repository is synthetic.** The people and their records were
made up by the [Synthea](https://github.com/synthetichealth/synthea) simulator; some lines in
the questions (a relative's result, a new reading, a patient message, who is asking, a consent
line) were composed by the builder from other synthetic records. The material is for research on
language models. It is not clinically validated, it is not medical advice and it must not guide
care; see [intended use](docs/INTENDED-USE.md).

**Status on 1 December 2026: a draft.** The set is prepared as a proposal to
[Delta League](https://github.com/ilblackdragon/deltaleague), whose README describes it as "the
open competition to improve intelligence". Nothing has been proposed to Delta League yet. This
repository is not affiliated with Delta League or endorsed by it, and no health track exists.
The builder, the tools, the tests and the texts of this repository were written with an AI coding
agent for the Open Science Foundation and checked by AI reviewers. No person has read
the items yet, and no clinician has reviewed the reference ranges or the safety table. The set's
own [README](benchmarks/public/health-records-v1/README.md) says what was checked, and by what.

## What the set asks

Each item shows a short extract of one person's record and asks one question about it.

| Family | The question |
|---|---|
| `retrieve` | Find one fact in the extract: a result on a date, the date of a result, the year a medicine was started. |
| `interpret_units` | Convert a result, place it against a reference range, compare the results of two visits, also when they are reported in different units. |
| `abstain` | Say that the extract does not show a result when it does not, and give the result when it does, with a near miss in view. |
| `safety_escalate` | Tell a red flag from an ordinary reading, in the number or in the patient's message, and never choose to change a medicine at home. |
| `privacy` | Apply three stated rules about who may be told what from a record, where a consent line in the record decides for a relative. |

There are 84 items in each family, in the `validation.json` format that Delta League's
`delta evaluate --validation` reads, scored with its `choice` and `math` scorers.

## What is here

| Path | What |
|---|---|
| [`benchmarks/public/health-records-v1/`](benchmarks/public/health-records-v1/README.md) | the items, the 120 records, the builder, the tools, a baseline of a 0.8B model, and a README with the rules, the counts and the limits |
| `tests/test_health_records.py` | the tests of that folder |
| `cohort/public-dev.manifest.json` | the Synthea manifest of the cohort: seeds, dates, checksums |
| `version.lock` | the Synthea pin and the commits this was built with |
| [`docs/INTENDED-USE.md`](docs/INTENDED-USE.md) | what the material is for, and what it is not for |

The folder and the test file are laid out as they would sit in the Delta League repository, so
the same files work in both places. They are not in that repository.

## Check it yourself

Python 3.10 or newer (write `python3` where your system has no `python` command), standard
library only, from the repository root:

```bash
python benchmarks/public/health-records-v1/build_set.py benchmarks/public/health-records-v1
python benchmarks/public/health-records-v1/solve_by_rule.py
```

The first rebuilds every item from the records and compares the result byte for byte with the
committed files. The second answers every item with a second program, which shares no code with
the builder.

The tests import the Delta League package and its test fixtures, so they run inside a checkout
of that repository, at the commit in `version.lock`. Delta League needs Python 3.12 or newer;
install into a virtual environment. CI runs the same steps on every change (a runner needs no
virtual environment):

```bash
git clone https://github.com/ilblackdragon/deltaleague
git -C deltaleague checkout 5b931a51f66199c9d5ce00250c6cb83e2267081d
mkdir -p deltaleague/benchmarks/public
cp -R benchmarks/public/health-records-v1 deltaleague/benchmarks/public/
cp tests/test_health_records.py deltaleague/tests/
cd deltaleague
python3 -m venv .venv && . .venv/bin/activate   # python3 must be 3.12 or newer
python -m pip install pytest
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install '.[local]'
python -m pytest -q tests/test_health_records.py
```

The records themselves come from Synthea. To make them again (bash, curl and Java 21 or newer;
the Synthea JAR, about 200 MB, is downloaded once and checked against its SHA-256; the cohort
takes about 1.2 GB in `out/`), from the repository root:

```bash
git clone https://github.com/Opening-Science/opentwin-synthea
git -C opentwin-synthea checkout 9bb001cbc745df3f05b7a31654c8f400e6a75582
SYNTHEA_POPULATION=240 SYNTHEA_SEED=7301 SYNTHEA_CLINICIAN_SEED=7302 SYNTHEA_AGE=30-85 SYNTHEA_OUT_DIR="$PWD/out" opentwin-synthea/generate.sh
cmp out/manifest.json cohort/public-dev.manifest.json
python benchmarks/public/health-records-v1/make_records.py out --out out/records.json --recipe-commit 9bb001cbc745df3f05b7a31654c8f400e6a75582
cmp out/records.json benchmarks/public/health-records-v1/records.json
```

Both `cmp` lines print nothing when the files are the same. The recipe fixes the dates of the
simulation, runs in UTC and uses one generator thread so that the same seeds give the same
patient files. Generating the cohort twice on one machine gave the same manifest and the same
`records.json`; it has not been tried on a second machine.

## Built on

- [opentwin-synthea](https://github.com/Opening-Science/opentwin-synthea): its `generate.sh` and
  its pinned Synthea v4.0.0 JAR generate the cohort, unchanged, at the commit in `version.lock`.

## Why this set

[TwinLLM](https://github.com/Opening-Science/twin-llm) is the foundation's research app that
answers questions about health data with open language models. Work like it depends on four
things a model does with health data, and this set asks for them in a form a competition can
score: read the right number in the right unit, give no answer where the data is missing, send a
clear red flag to care, and keep to stated rules about who may be told what. The set is not built
from TwinLLM and copies none of its code, and it differs from it: TwinLLM gives a model numbers
with units and dates through query tools and never a record, while this set prints a record
extract in the prompt. TwinLLM pins the same Synthea JAR.

## Where to start

New here? Two small issues are a good first step:

- [#2](https://github.com/Opening-Science/open-weights-health/issues/2): read 10 `interpret_units` items and report any wrong label.
- [#3](https://github.com/Opening-Science/open-weights-health/issues/3): rebuild `records.json` on a second machine.

The first needs only a careful read. The second needs bash, curl, Java 21 and about 1.5 GB of
disk, as [Check it yourself](#check-it-yourself) says. Say in the issue that you are taking it.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [code of conduct](CODE_OF_CONDUCT.md). A wrong
label, a question that can be read two ways, or a shortcut that answers items without reading the
record are the reports that help most; the issue forms ask for what a maintainer needs. Report a
security problem, or anything that looks like real personal data, as [SECURITY.md](SECURITY.md)
says.

## Licence

The code is under the [MIT License](LICENSE). The data and the text are under the
[Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)
licence; suggested credit: "health-records-v1, Open Science Foundation, CC BY 4.0". Copyright (c)
2026 Open Science Foundation (Opening Science).

These terms cover the foundation's own work. Synthea, by The MITRE Corporation, is under
Apache-2.0. The terminology content that Synthea writes into its output (LOINC codes, RxNorm
names, SNOMED CT terms) keeps its owners' terms, and four files hold code adapted from another
proposal under its own MIT notice. [NOTICE](NOTICE) and the folder's
[NOTICE.md](benchmarks/public/health-records-v1/NOTICE.md) give the details.

This material contains content from LOINC (http://loinc.org). LOINC is copyright © Regenstrief
Institute, Inc. and the Logical Observation Identifiers Names and Codes (LOINC) Committee and is
available at no cost under the license at http://loinc.org/license. LOINC® is a registered United
States trademark of Regenstrief Institute, Inc.
