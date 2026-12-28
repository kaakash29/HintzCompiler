from tests.assert_utils import assertContains
# Copyright (c) 2024–2025 Kumar Aakash. Released under the MIT License.

import unittest
from io import StringIO
from unittest.mock import patch
from hintzCompiler.compiler import Driver, parseAndBuildCompilationContextFromInput
from hintzCompiler.src.cfg import *
from hintzCompiler.src.StmtBuilderFacade import HintzStatementBuilder
from hintzCompiler.src.EditCfg import EditCfg

class TestEditingCFG(unittest.TestCase):

    # we need cfg editing APIs for what is being done here.

    def test_insert_after_replaces_old_predecessor(self):
        cfg = parseAndBuildCompilationContextFromInput(
            "int main() { int x; x = 1; return x; }"
        ).cfgs[0]
        previous = cfg.nodes[1]
        successor = previous.successors[0]
        inserted = CFGNode(id=cfg.stmt_id, stmt=HintzStatementBuilder(cfg).parse_statement("x = 2;"))

        EditCfg.addNodeAfter(cfg, previous.id, inserted)

        self.assertEqual([node.id for node in previous.successors], [inserted.id])
        self.assertEqual([node.id for node in inserted.predecessors], [previous.id])
        self.assertEqual([node.id for node in inserted.successors], [successor.id])
        self.assertEqual([node.id for node in successor.predecessors], [inserted.id])

    def test_insert_after_preserves_other_join_predecessors(self):
        cfg = parseAndBuildCompilationContextFromInput(
            "int main() { int x; if (1) { x = 1; } else { x = 2; } return x; }"
        ).cfgs[0]
        branch = next(node for node in cfg.nodes if isinstance(node.stmt, If))
        previous, other = branch.successors
        join = previous.successors[0]
        inserted = CFGNode(id=cfg.stmt_id, stmt=HintzStatementBuilder(cfg).parse_statement("x = 3;"))

        EditCfg.addNodeAfter(cfg, previous.id, inserted)

        self.assertEqual({node.id for node in join.predecessors}, {inserted.id, other.id})
        self.assertEqual([node.id for node in inserted.successors], [join.id])

    def test_ssa_phi_insertion_keeps_cfg_edges_reciprocal(self):
        cfg = Driver("""int main() {
            int x;
            if (1) { x = 42; } else { x = 7; }
            return x;
        }""").cfgs[0]
        for node in cfg.nodes:
            for successor in node.successors:
                self.assertTrue(any(pred is node for pred in successor.predecessors))
            for predecessor in node.predecessors:
                self.assertTrue(any(succ is node for succ in predecessor.successors))

    def test_dce_keeps_both_if_edges_when_first_branch_statement_is_dead(self):
        cfg = Driver("""int main() {
            int x; int dead;
            if (1) { dead = 3; x = 42; } else { x = 7; }
            return x;
        }""").cfgs[0]
        branch = next(node for node in cfg.nodes if isinstance(node.stmt, If))
        self.assertEqual(len(branch.successors), 2)
        for node in cfg.nodes:
            for successor in node.successors:
                self.assertTrue(any(pred is node for pred in successor.predecessors))
            for predecessor in node.predecessors:
                self.assertTrue(any(succ is node for succ in predecessor.successors))

    def test_dce_updates_phi_predecessor_when_dead_tail_is_removed(self):
        cfg = Driver("""int main() {
            int x; int dead;
            if (1) { x = 42; dead = 3; } else { x = 7; }
            return x;
        }""").cfgs[0]
        join = next(node for node in cfg.nodes if isinstance(node.stmt, IfJoin))
        phi = next(node.stmt.value for node in cfg.nodes if node.stmt._ssaIsPhi)
        self.assertEqual({arg._ssaIncomingPred.id for arg in phi.args},
                         {node.id for node in join.predecessors})

    def test_insert_simple_assignment(self):
        code = """
        int main() {
            int i;
            i = 23;
        }
        """
        ir = parseAndBuildCompilationContextFromInput(code)
        cfg = ir.cfgs[0]
        bbg = ir.bbgs[0]

        expected = """BB1: Nodes: [0, 1]  -> 
Fcn : main
[0] Declaration: [Variable(name='i', type_spec='int', attributes={})] -> 1
[1] Assignment(target=VarAccess(name='i'), value=Literal(value=23.0)) ->"""

        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            bbg.dump()
            cfg.dump()
            assertContains(mock_stdout.getvalue().strip(), expected)


        nodeAsText = "i = 12;";
        newAstNode = HintzStatementBuilder(cfg).parse_statement(nodeAsText)
        newCfgNode = CFGNode(id=cfg.stmt_id, stmt=newAstNode)
        EditCfg.addNodeAfter(cfg, 0, newCfgNode)

        expected = """BB1: Nodes: [0, 1]  -> 
Fcn : main
[0] Declaration: [Variable(name='i', type_spec='int', attributes={})] -> 2
[1] Assignment(target=VarAccess(name='i'), value=Literal(value=23.0)) ->
[2] Assignment(target=VarAccess(name='i'), value=Literal(value=12.0)) -> 1

CFG Version: 1 BBG Version: 0"""

        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            bbg.dump()
            cfg.dump()
            print(f"\nCFG Version: {cfg._version} BBG Version: {ir.bbgs[0]._createdWithVersion}")
            assertContains(mock_stdout.getvalue().strip(), expected)



    def test_simple_removal(self):
        code = """
        int main() {
            int i;
            i = 23;
        }
        """
        ir = parseAndBuildCompilationContextFromInput(code)
        cfg = ir.cfgs[0]
        EditCfg.deleteNode(cfg, 1)
        expected = """Fcn : main
[0] Declaration: [Variable(name='i', type_spec='int', attributes={})] ->"""

        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            cfg.dump()
            assertContains(mock_stdout.getvalue().strip(), expected)
