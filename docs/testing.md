# Testing

After `./scripts/setup-dev.sh`, run the full required gates:

```bash
./scripts/check.sh
```

This builds current dialect sources, runs Python and dialect tests, verifies
native compilation (including the installed CLI), and compiles and runs every
native-supported sample against its expected exit code, stdout, and stderr.
Missing tools, unclassified samples, unexpected results, or skipped Python tests
cause failure. The optional
MLIR Python-binding smoke test is explicitly disabled for this SDK configuration.
Reports and pipeline artifacts are written to `tools/check-results/`.

The sample inventory and expected results are in `samples/manifest.json`. Every
`.hz` sample must be listed: use `native` with expected exit code and output, or
`unsupported` with a reason. The check prints unsupported samples and records
all sample results in `tools/check-results/samples.json`; it does not run those
programs. Many older examples require features such as loops or function calls,
or contain uninitialized variables, so their expected native behavior cannot yet
be verified.

GitHub Actions runs the same `./scripts/check.sh` command on pushes and pull
requests. A wrong result from a native-supported sample fails the job; the
`pipeline-results` artifact includes `samples.json` along with the other reports.
Unsupported samples are reported but do not fail the default CI job.

To fail the complete check until every sample is supported, run:

```bash
./scripts/check.sh --require-all-samples
```

To run only the sample checker after setup and a dialect build:

```bash
.venv/bin/python scripts/check_samples.py
.venv/bin/python scripts/check_samples.py --require-all
```

When adding a sample, classify it in the manifest. Prefer `native` with explicit
expected results; change an `unsupported` entry to `native` when the missing
compiler features and a well-defined expected result are available. The strict
mode currently fails because unsupported samples remain.

For frontend-only development, this narrower command remains available:

```bash
.venv/bin/python -m pytest -q hintzCompiler/tests
```

Some integration tests skip without the native toolchain; this is not equivalent
to the full verification command. See [Building](building.md) for setup details.
