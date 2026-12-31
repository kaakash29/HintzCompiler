# Hintz Compiler

Hintz is a C89-inspired compiler project with a Python frontend and a custom MLIR dialect. The project focuses on a minimal, test-gated subset while the lowering pipeline expands.

## Docs Index

Start here:
- `docs/README.md`

Core docs:
- `docs/getting-started.md`
- `docs/web-testbed.md`
- `docs/cli.md`
- `docs/pipeline.md`
- `docs/architecture.md`
- `docs/ir.md`
- `docs/symbol-table.md`
- `docs/testing.md`

## Fresh checkout

On Ubuntu 24.04 / Linux Mint 22 (x86-64), from the repo root:

```bash
./scripts/setup-dev.sh
./scripts/check.sh
```

Setup creates a local Python environment and builds against LLVM/MLIR 19,
downloading a repository-local SDK if needed. No activation is required.
See [the build guide](docs/building.md) for host prerequisites, SDK selection,
repeatable setup and troubleshooting.
See [benchmarking](docs/benchmarking.md) for compilation and executable timing.

## Quick Start

Compile a Hintz program:

```bash
./scripts/hintz samples/scalar_pipeline.hz -o /tmp/hintz-scalar
/tmp/hintz-scalar
echo $?  # 42
```

The comparison examples `samples/comparison_equality.hz`,
`samples/comparison_signed.hz`, and `samples/comparison_results.hz` show
integer comparison results in the native pipeline. Compile them using the same
command; their exit codes are 1, 1, and 2 respectively.

The native pipeline also supports the scalar `if`/`else` examples
`samples/if_else.hz`, `samples/if_without_else.hz`, and `samples/if_nested.hz`.
Their exit codes are 42, 7, and 9 respectively. Loops are not yet supported.

For more complete examples, see `samples/grade_band.hz` (nested decisions,
exit code 3), `samples/order_discount.hz` (arithmetic and a decision, exit code
43), and `samples/below_freezing.hz` (signed comparison, exit code 1). These
programs communicate their results through their process exit codes.

Additional samples demonstrate unary operators (`samples/unary_expressions.hz`,
exit code 5), signed remainder (`samples/signed_remainder.hz`, exit code 1),
and short-circuit logic (`samples/logical_short_circuit.hz`, exit code 42).

## Web Testbed

The web testbed provides an interactive UI to inspect AST, CFG/BBG, dominators, SSA, and MLIR output.

Run it locally:

```bash
./hintzCompiler/hintz_web/run.sh
```

Open the UI at `http://127.0.0.1:5000`.

## License

This project is licensed under the [MIT License](LICENSE).
