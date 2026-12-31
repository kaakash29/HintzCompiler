# Benchmarking

After `./scripts/setup-dev.sh` and a dialect build, run:

```bash
.venv/bin/python scripts/benchmark.py
```

The benchmark compiles and runs every native-supported sample in
`samples/manifest.json`. It checks the expected exit code, stdout and stderr
after every build and every execution; a failed compilation, wrong result,
timeout, or unclassified sample causes the benchmark to fail. Samples marked
unsupported in the manifest are listed in the report but not benchmarked.

For each sample the default is one untimed compilation warmup, three timed
compilations, one untimed executable warmup and 20 timed executions. To select
samples or change the repetitions:

```bash
.venv/bin/python scripts/benchmark.py \
  --sample scalar_pipeline.hz --sample if_else.hz \
  --compile-runs 5 --runtime-runs 50 --warmups 2
```

Each run writes a uniquely named JSON report under `tools/benchmark-results/`.
Specify `--output PATH` for a particular filename; an existing file is never
overwritten. The report includes individual measurements, minimum, median,
mean, nearest-rank p95 and maximum in milliseconds, sample source hashes,
repetition counts, Git revision and working-tree status, platform, Python and
available compiler tool versions.

## What the numbers measure

- **Compilation** is wall-clock time for `scripts/hintz` to turn a source file
  into an executable, including Python and tool startup, frontend processing,
  Hintz/MLIR/LLVM lowering, Clang linking and file I/O. Each repetition uses a
  fresh output directory; the operating system may still cache files.
- **Runtime** is wall-clock time from starting the generated executable until
  it exits, including process startup and output capture. It is not isolated
  time spent inside generated instructions.

These samples are tiny and the language does not yet support native loops, so
process startup can dominate runtime. These numbers are useful as a baseline
for the current toolchain, not as a reliable measure of sustained generated-code
performance. Compare repeated runs on the same machine and workload; GitHub
hosted runners, background load, CPU scaling and file caches can vary. The tool
does not enforce regression thresholds or automatically compare reports.

The **Compiler benchmarks** GitHub Actions workflow is manually dispatched and
uploads its JSON report as `compiler-benchmark-results`. It does not run as a
required push/PR check, so noisy hosted-runner timing does not block changes.
Its logs and artifacts are subject to the repository's Actions access settings.
