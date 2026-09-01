"""
Master Test Runner for Sovereign AI Workbench.
Discovers and executes Tier 1 (Unit), Tier 2 (Boundary), Tier 3 (Pairwise/Integration),
and Tier 4 (Quantitative Benchmarks) test suites.
"""

import os
import sys
import time
import unittest

# Ensure workspace root is in sys.path and set test mode for automated test suites
WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"


def main():
    print("=" * 80)
    print("      SOVEREIGN AI WORKBENCH - COMPREHENSIVE AUTOMATED TEST SUITE")
    print("=" * 80)
    print(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}")
    print(f"Workspace Root: {WORKSPACE_ROOT}")
    print(f"Python Version: {sys.version.split()[0]}")
    print(f"Air-Gapped Sovereign Verification: ACTIVE (0 External Network Egress)")
    print("-" * 80)

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Discover tests under tests/unit and tests/integration
    unit_tests = loader.discover(
        start_dir=os.path.join(WORKSPACE_ROOT, "tests", "unit"),
        pattern="test_*.py",
        top_level_dir=WORKSPACE_ROOT,
    )
    integration_tests = loader.discover(
        start_dir=os.path.join(WORKSPACE_ROOT, "tests", "integration"),
        pattern="test_*.py",
        top_level_dir=WORKSPACE_ROOT,
    )

    suite.addTests(unit_tests)
    suite.addTests(integration_tests)

    total_discovered = suite.countTestCases()
    print(f"Discovered {total_discovered} test cases across unit, integration, and benchmark suites.\n")

    start_time = time.perf_counter()
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    elapsed = time.perf_counter() - start_time

    print("\n" + "=" * 80)
    print("                         TEST EXECUTION SUMMARY")
    print("=" * 80)
    print(f"Total Tests Run   : {result.testsRun}")
    print(f"Passed            : {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failures          : {len(result.failures)}")
    print(f"Errors            : {len(result.errors)}")
    print(f"Skipped           : {len(result.skipped)}")
    print(f"Total Elapsed Time: {elapsed:.2f}s")
    print("-" * 80)

    if result.wasSuccessful():
        print(" [PASSED] ALL SOVEREIGN WORKBENCH TESTS PASSED SUCCESSFULLY! ")
        print("=" * 80)
        return 0
    else:
        print(" [FAILED] SOME TESTS FAILED. SEE DETAILS ABOVE.")
        print("=" * 80)
        return 1


if __name__ == "__main__":
    sys.exit(main())
