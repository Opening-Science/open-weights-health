# Contributing

1. Open an issue first: what is wrong or missing, in about three lines. A wrong label, a question
   that can be read two ways and a shortcut that answers items without reading the record are
   the reports that help most.
2. Branch from `main` as `<issue-number>-<slug>`, for example `12-reproduce-command`.
3. One concern per pull request. Fill in the template: What, Behaviour, How tested, Closes #n.
4. Sign your commits (`git commit -S`); `main` accepts signed commits only.
   Commits and pull requests carry no AI attribution lines: no `Co-authored-by` for an AI tool
   and no "generated with" footer.
5. Before you push, from the repository root:

   ```bash
   python benchmarks/public/health-records-v1/build_set.py benchmarks/public/health-records-v1
   python benchmarks/public/health-records-v1/solve_by_rule.py
   git grep -nIF -e "$(printf '\342\200\223')" -e "$(printf '\342\200\224')"
   ```

   The first must end with "identical to the files here", the second must reach every item, and
   the third must print nothing. CI runs the same checks, and the test file inside a Delta League
   checkout.

The scripts need Python 3.10 or newer and use the standard library only. Do not add a
dependency. The test file is the exception: it imports the Delta League package and runs inside
a checkout of that repository, as the [README](README.md) shows.

A change to an item, a rule or a wording changes the item file and its seal (the SHA-256 in
`health-records-v1.sha256`). Make it in `config.json` or `build_set.py`, never in the item file
by hand, run
`python benchmarks/public/health-records-v1/build_set.py benchmarks/public/health-records-v1 --write`,
and commit the rebuilt files with it. Such a change makes two things stale that a maintainer has
to redo: the saved run under `baselines/`, which was made on the old item file, and the seal and
the numbers printed in the folder's README and NOTICE.md. Until then some tests fail and the CI
job "Tests inside a Delta League checkout" is red. Say so in the pull request. The folder and its
test are meant to stay identical to a copy that may be proposed to Delta League; the maintainers
of this repository carry an accepted change over to that copy.

No en dash or em dash (U+2013, U+2014) in any text. The third command above finds them in tracked
files, so `git add` a new file first.

Only synthetic data belongs here. Never commit real patient data, hidden evaluation items,
hidden records or hidden seeds, raw Synthea output, model weights, generated model text or the
Synthea JAR. Do not copy code from a source that publishes no licence. Code, data or text of
others needs a licence that fits MIT or CC BY 4.0 and an entry in NOTICE.

Add yourself to [CONTRIBUTORS.md](CONTRIBUTORS.md) in your first pull request.

By contributing you agree that your contribution is offered under the licences of this
repository: MIT for code, CC BY 4.0 for data and text. Report security problems as
[SECURITY.md](SECURITY.md) says.
