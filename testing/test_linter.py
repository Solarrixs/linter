#!/usr/bin/env python3
"""
Enhanced Automated Test Suite for Contrary Research Linter
Verifies all linting rules with before/after comparison and detailed violation tracking.
"""

import sys
import subprocess
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Set, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class ViolationDetail:
    """Detailed information about a specific violation."""
    line_number: int
    column: int
    message: str
    context: str
    suggestion: str


@dataclass
class RuleResult:
    """Detailed results for a specific rule."""
    rule_id: str
    rule_name: str
    violations_found: int
    expected_min: int
    expected_max: int
    status: str  # PASS, FAIL, NEW, MISSING, IMPROVED, DEGRADED
    violations: List[ViolationDetail]
    notes: str = ""


@dataclass
class TestRunResult:
    """Complete test run results with metadata."""
    timestamp: str
    total_violations: int
    total_rules_tested: int
    passed_rules: int
    failed_rules: int
    new_rules: int
    missing_rules: int
    rule_results: Dict[str, RuleResult]
    execution_time: float


@dataclass
class RuleTest:
    """Test expectations for a specific rule."""
    rule_id: str
    rule_name: str
    expected_min_violations: int
    expected_max_violations: int
    critical: bool = True


class LinterTestSuite:
    """Enhanced test suite with before/after comparison and detailed reporting."""
    
    def __init__(self):
        self.test_file = Path("test_comprehensive.md")
        self.linter_script = Path("linter.py")
        self.config_file = Path("linter_config.json")
        self.results_file = Path("test_results.json")
        self.baseline_file = Path("test_baseline.json")
        
        # Define expected test results for each rule
        self.rule_tests = {
            "R001": RuleTest("R001", "Dash Spacing", 4, 8),
            "R002": RuleTest("R002", "Quotation Period Placement", 3, 5),
            "R003": RuleTest("R003", "Relative Time Words", 4, 15),
            "R004a": RuleTest("R004a", "Single Digit Numbers", 3, 25),
            "R004b": RuleTest("R004b", "Thousand Notation", 0, 2),
            "R004c": RuleTest("R004c", "Thousand Notation Case", 0, 2),
            "R004d": RuleTest("R004d", "Decimal Precision", 0, 2),
            "R004e": RuleTest("R004e", "Currency Precision", 0, 2),
            "R005": RuleTest("R005", "Google Highlight URLs", 2, 4),
            "R006": RuleTest("R006", "Hyperlink Length", 2, 4),
            "R007a": RuleTest("R007a", "Banned Words", 5, 15),
            "R007b": RuleTest("R007b", "Banned Phrases", 3, 8),
            "R008": RuleTest("R008", "Oxford Comma", 3, 5),
            "R009": RuleTest("R009", "Co-founder Hyphenation", 3, 5),
            "R010a": RuleTest("R010a", "Early Stage Hyphenation", 2, 4),
            "R010b": RuleTest("R010b", "Series Capitalization", 3, 5),
            "R010c": RuleTest("R010c", "US Abbreviation", 2, 4),
            "R010d": RuleTest("R010d", "COVID-19 Reference", 2, 4),
            "R010e": RuleTest("R010e", "Ecommerce Spelling", 3, 5),
            "R010f": RuleTest("R010f", "Lidar Spelling", 2, 4),
            "R010g": RuleTest("R010g", "Startup Spelling", 2, 4),
            "R011": RuleTest("R011", "Time Format", 3, 5),
            "R012": RuleTest("R012", "Possessive S", 2, 10),
            "R013a": RuleTest("R013a", "Decades Apostrophe", 2, 4),
            "R013b": RuleTest("R013b", "Short Decades Apostrophe", 1, 3),
            "R014": RuleTest("R014", "Currency Range Format", 3, 5),
            "R015": RuleTest("R015", "Parenthetical Period Placement", 3, 5),
        }
        
    def load_baseline_results(self) -> Optional[TestRunResult]:
        """Load previous test results for comparison."""
        if not self.baseline_file.exists():
            return None
        
        try:
            with open(self.baseline_file, 'r') as f:
                data = json.load(f)
            
            # Convert back to TestRunResult object
            rule_results = {}
            for rule_id, rule_data in data.get('rule_results', {}).items():
                violations = [ViolationDetail(**v) for v in rule_data.get('violations', [])]
                rule_results[rule_id] = RuleResult(
                    rule_id=rule_data['rule_id'],
                    rule_name=rule_data['rule_name'],
                    violations_found=rule_data['violations_found'],
                    expected_min=rule_data['expected_min'],
                    expected_max=rule_data['expected_max'],
                    status=rule_data['status'],
                    violations=violations,
                    notes=rule_data.get('notes', '')
                )
            
            return TestRunResult(
                timestamp=data['timestamp'],
                total_violations=data['total_violations'],
                total_rules_tested=data['total_rules_tested'],
                passed_rules=data['passed_rules'],
                failed_rules=data['failed_rules'],
                new_rules=data.get('new_rules', 0),
                missing_rules=data.get('missing_rules', 0),
                rule_results=rule_results,
                execution_time=data.get('execution_time', 0.0)
            )
        except Exception as e:
            print(f"⚠️  Warning: Could not load baseline results: {e}")
            return None
    
    def save_results(self, results: TestRunResult) -> None:
        """Save current results as baseline for future comparisons."""
        try:
            # Convert to dict for JSON serialization
            data = asdict(results)
            
            with open(self.results_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            # Also save as baseline for next run
            with open(self.baseline_file, 'w') as f:
                json.dump(data, f, indent=2)
                
        except Exception as e:
            print(f"⚠️  Warning: Could not save results: {e}")
    
    def run_linter(self) -> tuple:
        """Run the linter on the test file and return parsed results."""
        if not self.test_file.exists():
            raise FileNotFoundError(f"Test file not found: {self.test_file}")
        
        if not self.linter_script.exists():
            raise FileNotFoundError(f"Linter script not found: {self.linter_script}")
        
        print(f"🧪 Running linter on {self.test_file}...")
        
        # Build command
        cmd = ["python3", str(self.linter_script), str(self.test_file)]
        if self.config_file.exists():
            cmd.extend(["--config", str(self.config_file)])
        
        try:
            # Run linter and capture output
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=Path.cwd()
            )
            
            if result.returncode not in [0, 1]:  # 0 = no violations, 1 = violations found
                print(f"❌ Linter failed with return code {result.returncode}")
                print(f"STDERR: {result.stderr}")
                return {}, 0
            
            return self._parse_linter_output(result.stdout)
            
        except Exception as e:
            print(f"❌ Error running linter: {e}")
            return {}, 0
    
    def _parse_linter_output(self, output: str) -> tuple:
        """Parse linter output to extract detailed violations by rule ID."""
        violations_by_rule = {}
        total_violations = 0
        
        # Parse the output to find violations
        lines = output.split('\n')
        current_violation = None
        
        for line in lines:
            # Look for violation lines like "Line 18:20 [R004a] Single Digit Numbers"
            violation_match = re.match(r'Line (\d+):(\d+) \[([^\]]+)\] (.+)', line)
            if violation_match:
                line_num = int(violation_match.group(1))
                column = int(violation_match.group(2))
                rule_id = violation_match.group(3)
                rule_name = violation_match.group(4)
                
                if rule_id not in violations_by_rule:
                    violations_by_rule[rule_id] = {
                        'count': 0,
                        'rule_name': rule_name,
                        'violations': []
                    }
                
                current_violation = {
                    'line_number': line_num,
                    'column': column,
                    'message': '',
                    'context': '',
                    'suggestion': ''
                }
                
                violations_by_rule[rule_id]['count'] += 1
                
            # Look for message lines
            elif line.strip().startswith('📍'):
                if current_violation:
                    current_violation['message'] = line.strip()[2:].strip()
                    
            # Look for context lines
            elif line.strip().startswith('📄 Context:'):
                if current_violation:
                    current_violation['context'] = line.strip()[11:].strip()
                    
            # Look for suggestion lines
            elif line.strip().startswith('💡 Suggestion:'):
                if current_violation:
                    current_violation['suggestion'] = line.strip()[14:].strip()
                    # Add completed violation to the list
                    for rule_id, rule_data in violations_by_rule.items():
                        if rule_data['count'] == len(rule_data['violations']) + 1:
                            rule_data['violations'].append(ViolationDetail(**current_violation))
                            break
                    current_violation = None
        
        # Extract total violations count
        total_match = re.search(r'Total violations: (\d+)', output)
        if total_match:
            total_violations = int(total_match.group(1))
        
        return violations_by_rule, total_violations
    
    def compare_with_baseline(self, current_results: Dict[str, RuleResult], 
                            baseline: Optional[TestRunResult]) -> Dict[str, str]:
        """Compare current results with baseline and return change analysis."""
        changes = {}
        
        if not baseline:
            for rule_id in current_results:
                changes[rule_id] = "NEW_RULE"
            return changes
        
        baseline_rule_ids = set(baseline.rule_results.keys())
        current_rule_ids = set(current_results.keys())
        
        # Check for new, missing, and changed rules
        for rule_id in current_rule_ids:
            if rule_id not in baseline_rule_ids:
                changes[rule_id] = "NEW_RULE"
            else:
                current_count = current_results[rule_id].violations_found
                baseline_count = baseline.rule_results[rule_id].violations_found
                
                if current_count > baseline_count:
                    changes[rule_id] = f"INCREASED (+{current_count - baseline_count})"
                elif current_count < baseline_count:
                    changes[rule_id] = f"DECREASED (-{baseline_count - current_count})"
                else:
                    changes[rule_id] = "UNCHANGED"
        
        for rule_id in baseline_rule_ids:
            if rule_id not in current_rule_ids:
                changes[rule_id] = "MISSING_RULE"
        
        return changes
    
    def run_comprehensive_test(self) -> bool:
        """Run the complete enhanced test suite with before/after analysis."""
        print("🚀 Starting Enhanced Contrary Research Linter Test Suite")
        print("=" * 70)
        
        start_time = time.time()
        
        # Load baseline results for comparison
        baseline = self.load_baseline_results()
        if baseline:
            print(f"📊 Loaded baseline from: {baseline.timestamp}")
            print(f"   Previous: {baseline.total_violations} violations, {baseline.passed_rules} passed")
        else:
            print("📊 No baseline found - this will be the first run")
        
        # Verify test files exist
        if not self.test_file.exists():
            print(f"❌ Test file not found: {self.test_file}")
            return False
        
        if not self.linter_script.exists():
            print(f"❌ Linter script not found: {self.linter_script}")
            return False
        
        print(f"📁 Test file: {self.test_file}")
        print(f"📁 Linter script: {self.linter_script}")
        print(f"📁 Config file: {self.config_file if self.config_file.exists() else 'Not found (using defaults)'}")
        
        # Run the linter
        violations_data = self.run_linter()
        
        if not violations_data or not violations_data[0]:
            print("❌ No violations found or linter failed to run")
            return False
        
        violations_by_rule, total_violations = violations_data
        
        # Build current results
        current_results = {}
        passed_rules = 0
        failed_rules = 0
        
        for rule_id, test in self.rule_tests.items():
            found_count = violations_by_rule.get(rule_id, {}).get('count', 0)
            found_violations = violations_by_rule.get(rule_id, {}).get('violations', [])
            
            # Determine status
            if test.expected_min_violations <= found_count <= test.expected_max_violations:
                status = "PASS"
                passed_rules += 1
            else:
                status = "FAIL"
                failed_rules += 1
            
            current_results[rule_id] = RuleResult(
                rule_id=rule_id,
                rule_name=test.rule_name,
                violations_found=found_count,
                expected_min=test.expected_min_violations,
                expected_max=test.expected_max_violations,
                status=status,
                violations=found_violations
            )
        
        # Compare with baseline
        changes = self.compare_with_baseline(current_results, baseline)
        
        # Create final results object
        execution_time = time.time() - start_time
        final_results = TestRunResult(
            timestamp=datetime.now().isoformat(),
            total_violations=total_violations,
            total_rules_tested=len(self.rule_tests),
            passed_rules=passed_rules,
            failed_rules=failed_rules,
            new_rules=len([c for c in changes.values() if c == "NEW_RULE"]),
            missing_rules=len([c for c in changes.values() if c == "MISSING_RULE"]),
            rule_results=current_results,
            execution_time=execution_time
        )
        
        # Save results
        self.save_results(final_results)
        
        # Display detailed results
        self._display_detailed_results(final_results, baseline, changes)
        
        return failed_rules == 0
    
    def _display_detailed_results(self, current: TestRunResult, 
                                baseline: Optional[TestRunResult], 
                                changes: Dict[str, str]) -> None:
        """Display comprehensive before/after results analysis."""
        
        print(f"\n📊 DETAILED TEST RESULTS ANALYSIS")
        print("=" * 70)
        
        # Summary comparison
        if baseline:
            print(f"📈 BEFORE vs AFTER COMPARISON:")
            print(f"   📊 Total Violations: {baseline.total_violations} → {current.total_violations} "
                  f"({'+' if current.total_violations > baseline.total_violations else ''}"
                  f"{current.total_violations - baseline.total_violations})")
            print(f"   ✅ Passed Rules: {baseline.passed_rules} → {current.passed_rules} "
                  f"({'+' if current.passed_rules > baseline.passed_rules else ''}"
                  f"{current.passed_rules - baseline.passed_rules})")
            print(f"   ❌ Failed Rules: {baseline.failed_rules} → {current.failed_rules} "
                  f"({'+' if current.failed_rules > baseline.failed_rules else ''}"
                  f"{current.failed_rules - baseline.failed_rules})")
        
        print(f"\n⏱️  Execution Time: {current.execution_time:.2f}s")
        print(f"📅 Timestamp: {current.timestamp}")
        print()
        
        # Detailed rule-by-rule analysis
        print("📋 RULE-BY-RULE ANALYSIS:")
        print("-" * 70)
        
        # Group rules by status for better organization
        status_groups = {
            "PASS": [],
            "FAIL": [],
            "NEW": [],
            "MISSING": []
        }
        
        for rule_id, result in current.rule_results.items():
            change = changes.get(rule_id, "UNKNOWN")
            
            if change == "NEW_RULE":
                status_groups["NEW"].append((rule_id, result, change))
            elif change == "MISSING_RULE":
                status_groups["MISSING"].append((rule_id, result, change))
            elif result.status == "PASS":
                status_groups["PASS"].append((rule_id, result, change))
            else:
                status_groups["FAIL"].append((rule_id, result, change))
        
        # Display each group
        for group_name, group_rules in status_groups.items():
            if not group_rules:
                continue
                
            icon = {"PASS": "✅", "FAIL": "❌", "NEW": "🆕", "MISSING": "❓"}[group_name]
            print(f"\n{icon} {group_name} RULES ({len(group_rules)}):")
            
            for rule_id, result, change in group_rules:
                change_indicator = ""
                if change.startswith("INCREASED"):
                    change_indicator = f" 📈 {change}"
                elif change.startswith("DECREASED"):
                    change_indicator = f" 📉 {change}"
                elif change == "UNCHANGED":
                    change_indicator = " ➡️ UNCHANGED"
                elif change == "NEW_RULE":
                    change_indicator = " 🆕 NEW"
                
                print(f"   {result.rule_id:6} | {result.rule_name:30} | "
                      f"Found: {result.violations_found:2} | "
                      f"Expected: {result.expected_min}-{result.expected_max}{change_indicator}")
                
                # Show sample violations for failed rules
                if result.status == "FAIL" and result.violations:
                    print(f"      💡 Sample violations:")
                    for violation in result.violations[:2]:  # Show first 2
                        print(f"         Line {violation.line_number}: {violation.message}")
                    if len(result.violations) > 2:
                        print(f"         ... and {len(result.violations) - 2} more")
        
        # Final summary
        print("\n" + "=" * 70)
        if current.failed_rules == 0:
            print("🎉 ALL TESTS PASSED! Linter is working correctly.")
            if baseline and current.total_violations != baseline.total_violations:
                print(f"📊 Violation count changed: {baseline.total_violations} → {current.total_violations}")
        else:
            print(f"❌ {current.failed_rules} TESTS FAILED! Please review the failed rules above.")
        
        print(f"\n📄 Detailed results saved to: {self.results_file}")
        print(f"📄 Baseline updated: {self.baseline_file}")


def main():
    """Main entry point for the enhanced test suite."""
    suite = LinterTestSuite()
    
    try:
        success = suite.run_comprehensive_test()
        
        # Exit with appropriate code
        sys.exit(0 if success else 1)
        
    except KeyboardInterrupt:
        print("\n⚠️  Test interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"❌ Critical test error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(2)


if __name__ == "__main__":
    main()