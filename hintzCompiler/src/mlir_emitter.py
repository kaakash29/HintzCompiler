# Copyright (c) 2024–2025 Kumar Aakash. Released under the MIT License.

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Sequence

from hintzCompiler.src.ir_nodes import (
    IRNode,
    Function,
    Block,
    Return,
    BinaryOp,
    Literal,
    Declaration,
    If,
    IfJoin,
    While,
    DoWhile,
    For,
    Switch,
    Break,
    Goto,
    Label,
    Assignment,
    Call,
    VarAccess,
    FunctionCall,
    FieldAccess,
    ArrayAccess,
    UnaryOp,
)


class MLIREmitterError(Exception):
    pass


@dataclass
class _EmitState:
    lines: List[str]
    indent: int
    next_value_id: int
    var_slots: Dict[str, str] = field(default_factory=dict)


class MLIREmitter:
    def __init__(self) -> None:
        self._state = _EmitState(lines=[], indent=0, next_value_id=0)
        self._saw_return = False
        self._next_logic_id = 0

    def emit_cfgs(self, cfgs: Sequence) -> str:
        self._state = _EmitState(lines=[], indent=0, next_value_id=0)
        self._next_logic_id = 0
        self._emit_line("module {")
        self._state.indent += 1

        for cfg in cfgs:
            self._emit_function_from_cfg(cfg)

        self._state.indent -= 1
        self._emit_line("}")
        return "\n".join(self._state.lines)

    def _emit_function_from_cfg(self, cfg) -> None:
        fcn: Function = cfg.fcn
        self._saw_return = False
        self._state.var_slots.clear()
        args = ", ".join(f"%arg{i}: i64" for i in range(len(fcn.params)))
        self._emit_line(f"func.func @{fcn.name}({args}) -> i64 {{")
        self._state.indent += 1

        if any(isinstance(node.stmt, If) for node in cfg.nodes):
            self._emit_branching_cfg(cfg)
        else:
            nodes = {node.id: node for node in cfg.nodes}
            for node_id in cfg.get_dfs_traversal_order():
                self._emit_stmt(nodes[node_id].stmt)

        self._state.indent -= 1
        self._emit_line("}")

        if not self._saw_return:
            raise MLIREmitterError(
                f"Function '{fcn.name}' has no return; only value returns are supported."
            )

    def _emit_branching_cfg(self, cfg) -> None:
        if not cfg.fcn._isInSSA:
            raise MLIREmitterError("Branch emission requires SSA conversion.")
        reachable = []
        seen = set()
        def visit(node):
            if node.id in seen:
                return
            seen.add(node.id)
            reachable.append(node)
            # A return terminates execution even if the frontend CFG has an
            # artificial edge to the enclosing join.
            if not isinstance(node.stmt, Return):
                for successor in node.successors:
                    visit(successor)
        visit(cfg.nodes[0])
        # Allocate slots in the entry block so they dominate every branch.
        for node in reachable:
            if isinstance(node.stmt, Assignment) and isinstance(node.stmt.target, VarAccess):
                self._ensure_var_slot(node.stmt.target.name)

        edge_copies = {}
        covered_phis = set()
        for join in reachable:
            if not isinstance(join.stmt, IfJoin):
                continue
            current = join
            while len(current.successors) == 1 and current.successors[0].stmt._ssaIsPhi:
                current = current.successors[0]
                covered_phis.add(current.id)
                stmt = current.stmt
                if not isinstance(stmt, Assignment) or not isinstance(stmt.value, FunctionCall):
                    raise MLIREmitterError("Malformed phi assignment.")
                incoming = {}
                for arg in stmt.value.args:
                    pred = getattr(arg, "_ssaIncomingPred", None)
                    if not isinstance(arg, VarAccess) or pred is None or pred.id in incoming:
                        raise MLIREmitterError("Phi inputs lack unique incoming edges.")
                    incoming[pred.id] = arg
                if set(incoming) != {pred.id for pred in join.predecessors}:
                    raise MLIREmitterError("Phi inputs do not match incoming edges; a value may be uninitialized.")
                for pred_id, arg in incoming.items():
                    edge_copies.setdefault((pred_id, join.id), []).append((stmt.target.name, arg))

        if any(node.stmt._ssaIsPhi and node.id not in covered_phis for node in reachable):
            raise MLIREmitterError("Unsupported phi outside an if join.")

        def destination(source, target):
            edge = (source.id, target.id)
            return f"^edge_{edge[0]}_{edge[1]}" if edge in edge_copies else f"^node_{target.id}"

        self._emit_line(f"cf.br ^node_{reachable[0].id}")
        for node in reachable:
            self._emit_line(f"^node_{node.id}:")
            stmt = node.stmt
            if isinstance(stmt, If):
                if len(node.successors) == 1:
                    # Both paths converge immediately; still evaluate the condition.
                    self._emit_expr(stmt.condition)
                    self._emit_line(f"cf.br {destination(node, node.successors[0])}")
                    continue
                if len(node.successors) != 2:
                    raise MLIREmitterError("An if requires distinct true and false edges.")
                value = self._emit_expr(stmt.condition)
                zero, condition = self._fresh_value(), self._fresh_value()
                self._emit_line(f"{zero} = arith.constant 0 : i64")
                self._emit_line(f"{condition} = arith.cmpi ne, {value}, {zero} : i64")
                self._emit_line(f"cf.cond_br {condition}, {destination(node, node.successors[0])}, {destination(node, node.successors[1])}")
            elif isinstance(stmt, Return):
                self._emit_stmt(stmt)
            else:
                if not isinstance(stmt, IfJoin) and not stmt._ssaIsPhi:
                    self._emit_stmt(stmt)
                if len(node.successors) != 1:
                    raise MLIREmitterError(f"Unsupported CFG node with {len(node.successors)} successors.")
                self._emit_line(f"cf.br {destination(node, node.successors[0])}")

        for (pred_id, join_id), copies in edge_copies.items():
            self._emit_line(f"^edge_{pred_id}_{join_id}:")
            # Load all values before storing any, preserving simultaneous phi semantics.
            values = [(target, self._emit_expr(arg)) for target, arg in copies]
            for target, value in values:
                self._emit_line(f"hintz.store {value}, {self._lookup_var_slot(target)} : i64, memref<i64>")
            self._emit_line(f"cf.br ^node_{join_id}")

    def _emit_block_or_stmt(self, node: IRNode) -> None:
        if isinstance(node, Block):
            for stmt in node.statements:
                self._emit_stmt(stmt)
        else:
            self._emit_stmt(node)

    def _emit_stmt(self, stmt: IRNode) -> None:
        if isinstance(stmt, Declaration):
            # The frontend rewrites locals into SSA-style names (`x1`, `x2`, ...).
            # Storage is therefore created lazily when a concrete SSA value is used.
            return

        if isinstance(stmt, Assignment):
            if not isinstance(stmt.target, VarAccess):
                raise MLIREmitterError(
                    "Only scalar variable assignments are supported in MLIR emission."
                )
            value = self._emit_expr(stmt.value)
            slot = self._ensure_var_slot(stmt.target.name)
            self._emit_line(f"hintz.store {value}, {slot} : i64, memref<i64>")
            return

        if isinstance(stmt, Return):
            if stmt.value is None:
                raise MLIREmitterError("Return without a value is not supported.")
            value = self._emit_expr(stmt.value)
            self._emit_line(f"hintz.return {value} : i64")
            self._saw_return = True
            return

        if isinstance(
            stmt,
            (
                If,
                While,
                DoWhile,
                For,
                Switch,
                Break,
                Goto,
                Label,
                Call,
                FunctionCall,
                FieldAccess,
                ArrayAccess,
                UnaryOp,
                Block,
            ),
        ):
            raise MLIREmitterError(
                f"Unsupported control/stmt node in CFG emission: {stmt.__class__.__name__}"
            )

        raise MLIREmitterError(
            f"Unsupported statement in CFG emission: {stmt.__class__.__name__}"
        )

    def _emit_expr(self, expr: IRNode) -> str:
        if isinstance(expr, Literal):
            return self._emit_const(expr)
        if isinstance(expr, VarAccess):
            slot = self._lookup_var_slot(expr.name)
            name = self._fresh_value()
            self._emit_line(f"{name} = hintz.load {slot} : memref<i64> -> i64")
            return name
        if isinstance(expr, UnaryOp):
            op = self._normalize_op(expr.op)
            if expr.is_postfix or op not in ("-", "!"):
                raise MLIREmitterError(f"Unsupported unary op: {op}")
            operand = self._emit_expr(expr.operand)
            zero = self._emit_const(Literal(value=0))
            result = self._fresh_value()
            dialect_op = "sub" if op == "-" else "eq"
            self._emit_line(f"{result} = hintz.{dialect_op} {zero}, {operand} : i64")
            return result
        if isinstance(expr, BinaryOp):
            op = self._normalize_op(expr.op)
            if op in ("&&", "||"):
                return self._emit_short_circuit(expr, op)
            dialect_op = {
                "+": "add",
                "-": "sub",
                "*": "mul",
                "/": "div",
                "%": "rem",
                "==": "eq",
                "!=": "ne",
                "<": "lt",
                "<=": "le",
                ">": "gt",
                ">=": "ge",
            }.get(op)
            if dialect_op is None:
                raise MLIREmitterError(f"Unsupported binary op: {op}")
            lhs = self._emit_expr(expr.left)
            rhs = self._emit_expr(expr.right)
            name = self._fresh_value()
            self._emit_line(
                f"{name} = hintz.{dialect_op} {lhs}, {rhs} : i64"
            )
            return name

        raise MLIREmitterError(f"Unsupported expression: {expr.__class__.__name__}")

    def _emit_short_circuit(self, expr: BinaryOp, op: str) -> str:
        label = self._next_logic_id
        self._next_logic_id += 1
        rhs_label = f"^logic_rhs_{label}"
        short_label = f"^logic_short_{label}"
        join_label = f"^logic_join_{label}"

        lhs = self._emit_expr(expr.left)
        zero = self._emit_const(Literal(value=0))
        condition = self._fresh_value()
        self._emit_line(f"{condition} = arith.cmpi ne, {lhs}, {zero} : i64")
        true_dest, false_dest = ((rhs_label, short_label) if op == "&&"
                                 else (short_label, rhs_label))
        self._emit_line(f"cf.cond_br {condition}, {true_dest}, {false_dest}")

        self._emit_line(f"{rhs_label}:")
        rhs = self._emit_expr(expr.right)
        rhs_zero = self._emit_const(Literal(value=0))
        normalized = self._fresh_value()
        self._emit_line(f"{normalized} = hintz.ne {rhs}, {rhs_zero} : i64")
        self._emit_line(f"cf.br {join_label}({normalized} : i64)")

        self._emit_line(f"{short_label}:")
        short_value = self._emit_const(Literal(value=0 if op == "&&" else 1))
        self._emit_line(f"cf.br {join_label}({short_value} : i64)")
        result = self._fresh_value()
        self._emit_line(f"{join_label}({result}: i64):")
        return result

    def _emit_const(self, lit: Literal) -> str:
        value = lit.value
        if isinstance(value, float):
            if not value.is_integer():
                raise MLIREmitterError(f"Non-integer literal not supported: {value}")
            value = int(value)
        elif isinstance(value, int):
            value = int(value)
        else:
            raise MLIREmitterError(f"Literal type not supported: {type(value).__name__}")

        name = self._fresh_value()
        self._emit_line(f"{name} = hintz.const {value} : i64")
        return name

    def _normalize_op(self, op) -> str:
        if hasattr(op, "value"):
            return str(op.value)
        return str(op)

    def _fresh_value(self) -> str:
        name = f"%{self._state.next_value_id}"
        self._state.next_value_id += 1
        return name

    def _ensure_var_slot(self, var_name: str) -> str:
        slot = self._state.var_slots.get(var_name)
        if slot is not None:
            return slot

        slot = self._fresh_value()
        self._state.var_slots[var_name] = slot
        self._emit_line(f"{slot} = hintz.alloca : memref<i64>")
        return slot

    def _lookup_var_slot(self, var_name: str) -> str:
        slot = self._state.var_slots.get(var_name)
        if slot is None:
            raise MLIREmitterError(
                f"Read of variable '{var_name}' is unsupported before assignment."
            )
        return slot

    def _emit_line(self, text: str) -> None:
        self._state.lines.append(("    " * self._state.indent) + text)


def emit_mlir(comp_ctx_or_cfgs) -> str:
    if hasattr(comp_ctx_or_cfgs, "cfgs"):
        return MLIREmitter().emit_cfgs(comp_ctx_or_cfgs.cfgs)
    if isinstance(comp_ctx_or_cfgs, Iterable):
        return MLIREmitter().emit_cfgs(list(comp_ctx_or_cfgs))
    raise MLIREmitterError(
        "emit_mlir expects a CompilationContext (with .cfgs) or a list of CFGs."
    )
