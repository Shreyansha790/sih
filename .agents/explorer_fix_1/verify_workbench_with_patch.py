"""
Verification script that monkeypatches ASTSecurityVisitor in memory and runs the entire 225 test suite.
Does NOT modify source files on disk (read-only explorer).
"""

import os
import sys
import unittest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

AGENTS_DIR = os.path.dirname(__file__)
if AGENTS_DIR not in sys.path:
    sys.path.insert(0, AGENTS_DIR)

import sovereign_workbench.sandbox.ast_security as ast_sec_mod
from test_ast_strategy import ProposedASTSecurityVisitor

# Monkeypatch the visitor class in memory for this verification run
ast_sec_mod.ASTSecurityVisitor = ProposedASTSecurityVisitor

# Now import and run the master test suite
import tests.run_all_tests as runner_mod

print("Running full master test suite with proposed AST security patch in-memory...")
exit_code = runner_mod.main()
sys.exit(exit_code)
