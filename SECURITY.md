# Security

Report a security problem privately through
[GitHub's private vulnerability reporting](https://github.com/Opening-Science/open-weights-health/security/advisories/new),
not in a public issue.

This repository holds data files, Python scripts that use the standard library only, and one
test file that imports pytest and the Delta League package. Nothing in it runs as a service. Of
the scripts, only `ask_model.py` sends a request, and it refuses any endpoint that is not on the
same machine, follows no redirect and uses no proxy.

Every record in this repository is synthetic. No hidden evaluation material exists; if any is
ever made, no hidden item, record or seed belongs here. If you find what looks like real personal
data, report it the same way.
