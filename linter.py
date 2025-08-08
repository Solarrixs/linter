import re
import argparse
import logging
from pathlib import Path
from typing import List, Dict, Tuple, NamedTuple
from dataclasses import dataclass


@dataclass
class LintViolation:
    """Represents a single linting rule violation with contextual information."""
    rule_id: str
    rule_name: str
    line_number: int
    column: int
    message: str
    context: str
    suggestion: str = ""
    severity: str = "error"


class MarkdownLinter:
    """
    Comprehensive linter for research writing markdown files.
    Enforces standardized writing conventions and formatting rules.
    """
    
    def __init__(self):
        """Initialize linter with hardcoded rule configurations."""
        self.violations: List[LintViolation] = []
        
        # Rule 3: Relative time words to flag
        self.relative_words = {
            'currently', 'recently', 'now', 'lately', 'nowadays', 
            'these days', 'at present', 'presently', 'today', 'last year', 'this year', 'last month', 'this month',
            'last week', 'this week', 'yesterday', 'tomorrow', 'next week', 'next month', 'next year'
        }
        
        # Rule 7: Banned marketing/subjective words
        self.banned_words = {
            'revolutionary', 'seamlessly', 'seamless', 'exponential', 
            'exponentially', 'leverage', 'poised', 'boasts', 'unicorn', 
            'our', 'i', 'you', 'ultimately'
        }
        
        # Rule 7: Banned phrases (case-insensitive)
        self.banned_phrases = {
            'has been', 'has shown', 'has seen', 'that included', 'as well as'
        }
        
        # Number words for Rule 4
        self.number_words = {
            1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five',
            6: 'six', 7: 'seven', 8: 'eight', 9: 'nine'
        }
        
        self.logger = self._setup_logging()
    
    def _setup_logging(self) -> logging.Logger:
        """Configure structured logging for linter operations."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        return logging.getLogger(__name__)
    
    def _add_violation(self, rule_id: str, rule_name: str, line_num: int, 
                      column: int, message: str, context: str, 
                      suggestion: str = "", severity: str = "error") -> None:
        """Add a violation to the violations list with full context."""
        violation = LintViolation(
            rule_id=rule_id,
            rule_name=rule_name,
            line_number=line_num,
            column=column,
            message=message,
            context=context,
            suggestion=suggestion,
            severity=severity
        )
        self.violations.append(violation)
    
    def _is_in_code_block(self, line_num: int, lines: List[str]) -> bool:
        """Check if the current line is within a markdown code block."""
        in_code_block = False
        for i in range(line_num):
            line = lines[i].strip()
            if line.startswith('```'):
                in_code_block = not in_code_block
        return in_code_block
    
    def _find_original_position(self, original_line: str, modified_line: str, modified_pos: int) -> int:
        """
        Find the corresponding position in the original line after URL removal.
        This is a simplified approach that works for most cases.
        """
        # If the modified line is the same length, positions match
        if len(original_line) == len(modified_line):
            return modified_pos
        
        # For now, use a simple approach: find the character sequence around the position
        # in the modified line and locate it in the original line
        window = 5  # Look for 5 characters before and after
        start_pos = max(0, modified_pos - window)
        end_pos = min(len(modified_line), modified_pos + window + 1)
        search_text = modified_line[start_pos:end_pos]
        
        # Find this sequence in the original line
        original_pos = original_line.find(search_text)
        if original_pos != -1:
            return original_pos + (modified_pos - start_pos)
        
        # Fallback: return the same position
        return modified_pos if modified_pos < len(original_line) else -1
    
    def rule_1_dash_spacing(self, lines: List[str]) -> None:
        """Rule 1: En dashes and em dashes must have spaces around them."""
        # Pattern for dashes with incorrect spacing
        # Matches: A–A, A –A, A– A (but not A – A which is correct)
        dash_patterns = [
            # No spaces on either side: A–A
            re.compile(r'(\S)(–|—)(\S)'),
            # Space before but not after: A –A  
            re.compile(r'(\S)\s+(–|—)(\S)'),
            # Space after but not before: A– A
            re.compile(r'(\S)(–|—)\s+(\S)')
        ]
        
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            for pattern in dash_patterns:
                for match in pattern.finditer(line):
                    context = line[max(0, match.start()-10):match.end()+10]
                    
                    # Determine the specific issue and suggestion
                    if pattern == dash_patterns[0]:  # No spaces: A–A
                        suggestion = f"Change '{match.group()}' to '{match.group(1)} {match.group(2)} {match.group(3)}'"
                    elif pattern == dash_patterns[1]:  # Space before only: A –A
                        suggestion = f"Change '{match.group(1)} {match.group(2)}{match.group(3)}' to '{match.group(1)} {match.group(2)} {match.group(3)}'"
                    else:  # Space after only: A– A
                        suggestion = f"Change '{match.group(1)}{match.group(2)} {match.group(3)}' to '{match.group(1)} {match.group(2)} {match.group(3)}'"
                    
                    self._add_violation(
                        "R001", "Dash Spacing",
                        line_num, match.start(),
                        "En/em dashes must have spaces around them",
                        context,
                        suggestion
                    )
    
    def rule_2_periods_in_quotes(self, lines: List[str]) -> None:
        """Rule 2: Periods should go inside quotation marks."""
        # Pattern for period outside quotes: "text".
        period_outside_pattern = re.compile(r'"([^"]*)"\.', re.IGNORECASE)
        
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            for match in period_outside_pattern.finditer(line):
                context = line[max(0, match.start()-10):match.end()+10]
                self._add_violation(
                    "R002", "Quotation Period Placement",
                    line_num, match.start(),
                    "Periods should go inside quotation marks",
                    context,
                    f'Change "{match.group(1)}".' + f' to "{match.group(1)}."'
                )
    
    def rule_3_relative_words(self, lines: List[str]) -> None:
        """Rule 3: Flag relative time words that should be replaced with specific dates."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            words = re.findall(r'\b\w+\b', line.lower())
            for word in words:
                if word in self.relative_words:
                    # Find position of the word in original line
                    word_pattern = re.compile(r'\b' + re.escape(word) + r'\b', re.IGNORECASE)
                    for match in word_pattern.finditer(line):
                        context = line[max(0, match.start()-15):match.end()+15]
                        self._add_violation(
                            "R003", "Relative Time Words",
                            line_num, match.start(),
                            f"Avoid relative time word '{match.group()}' - use specific dates",
                            context,
                            "Replace with specific timestamp or date",
                            "warning"
                        )
    
    def rule_4_number_formatting(self, lines: List[str]) -> None:
        """Rule 4: Enforce number formatting standards."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            # Remove URLs from the line before checking numbers
            url_pattern = re.compile(r'\[([^\]]*)\]\([^)]+\)|https?://[^\s\)]+')
            line_without_urls = url_pattern.sub(' ', line)
            
            # Find all single digits 1-9 and check each one individually
            single_digit_pattern = re.compile(r'\b([1-9])(?!\d)', re.IGNORECASE)
            
            for match in single_digit_pattern.finditer(line_without_urls):
                digit = match.group(1)
                start_pos = match.start()
                end_pos = match.end()
                
                # Get context around the digit for analysis
                context_start = max(0, start_pos - 20)
                context_end = min(len(line_without_urls), end_pos + 20)
                context = line_without_urls[context_start:context_end].lower()
                
                # Check if this digit should be excluded (stay numeric)
                should_exclude = False
                
                # Check for decimal numbers (X.Y)
                if start_pos > 0 and line_without_urls[start_pos-1:start_pos] == '.':
                    should_exclude = True
                if end_pos < len(line_without_urls) and line_without_urls[end_pos:end_pos+1] == '.':
                    should_exclude = True
                
                # Check for currency symbols
                if start_pos > 0 and line_without_urls[start_pos-1:start_pos] == '$':
                    should_exclude = True
                
                # Check for percentage symbol
                if end_pos < len(line_without_urls) and line_without_urls[end_pos:end_pos+1] == '%':
                    should_exclude = True
                
                # Check for degrees symbol
                if end_pos < len(line_without_urls) and line_without_urls[end_pos:end_pos+1] == '°':
                    should_exclude = True
                
                # Check for ordinals (1st, 2nd, 3rd, 4th, etc.)
                ordinal_pattern = re.compile(r'\b' + re.escape(digit) + r'(?:st|nd|rd|th)\b', re.IGNORECASE)
                if ordinal_pattern.search(line_without_urls[start_pos:end_pos+3]):
                    should_exclude = True
                
                # Check for ranges (X-Y, X–Y, X—Y)
                range_pattern = re.compile(r'\b' + re.escape(digit) + r'\s*[-–—]\s*\d', re.IGNORECASE)
                if range_pattern.search(line_without_urls[start_pos:end_pos+5]):
                    should_exclude = True
                
                # Check for large units (million, billion, trillion, K)
                large_units = ['million', 'billion', 'trillion', 'k']
                for unit in large_units:
                    if unit in context[context.find(digit):]:
                        # Check if the unit appears shortly after the digit
                        after_digit = context[context.find(digit):context.find(digit)+15]
                        if unit in after_digit:
                            should_exclude = True
                            break
                
                # Check for month names
                months = ['january', 'february', 'march', 'april', 'may', 'june',
                         'july', 'august', 'september', 'october', 'november', 'december']
                for month in months:
                    if month in context:
                        should_exclude = True
                        break
                
                # Check for time-related words
                time_words = ['century', 'decade', 'decades', 'year', 'years']
                for word in time_words:
                    if word in context:
                        should_exclude = True
                        break
                
                # Check for date patterns (/)
                if '/' in context:
                    should_exclude = True
                
                # If not excluded, add violation
                if not should_exclude:
                    # Find the corresponding position in the original line
                    original_match_start = self._find_original_position(line, line_without_urls, start_pos)
                    if original_match_start == -1:
                        continue
                        
                    digit_int = int(digit)
                    context_orig = line[max(0, original_match_start-10):original_match_start+10]
                    self._add_violation(
                        "R004a", "Single Digit Numbers",
                        line_num, original_match_start,
                        f"Numbers 1-9 should be spelled out: '{digit}'",
                        context_orig,
                        f"Change '{digit}' to '{self.number_words[digit_int]}'"
                    )
            
            # Check for incorrect thousand notation (100,000 or 100k instead of 100K)
            thousand_pattern = re.compile(r'\b(\d{1,3}),(\d{3})\b|\b(\d+)k\b')
            for match in thousand_pattern.finditer(line):
                context = line[max(0, match.start()-10):match.end()+10]
                if match.group(1):  # Comma notation like 100,000
                    self._add_violation(
                        "R004b", "Thousand Notation",
                        line_num, match.start(),
                        "Use 'K' for thousands instead of comma notation",
                        context,
                        f"Change '{match.group()}' to '{match.group(1)}K'"
                    )
                elif match.group(3):  # Lowercase k
                    self._add_violation(
                        "R004c", "Thousand Notation Case",
                        line_num, match.start(),
                        "Use uppercase 'K' for thousands",
                        context,
                        f"Change '{match.group()}' to '{match.group(3)}K'"
                    )
            
            # Check for decimal precision (round only when 2+ decimal places exist)
            decimal_pattern = re.compile(r'\b(\d+\.\d{2,})(%)|\$(\d+\.\d{2,})\b')
            for match in decimal_pattern.finditer(line):
                context = line[max(0, match.start()-10):match.end()+10]
                if match.group(1):  # Percentage with 2+ decimals
                    number = float(match.group(1))
                    rounded = round(number, 1)
                    # Only suggest change if rounding actually changes the value
                    if rounded != number:
                        self._add_violation(
                            "R004d", "Decimal Precision",
                            line_num, match.start(),
                            "Round numbers to one decimal place when 2+ decimals present",
                            context,
                            f"Change '{match.group(1)}%' to '{rounded}%'"
                        )
                elif match.group(3):  # Currency with 2+ decimals
                    number = float(match.group(3))
                    rounded = round(number, 1)
                    # Only suggest change if rounding actually changes the value
                    if rounded != number:
                        self._add_violation(
                            "R004e", "Currency Precision",
                            line_num, match.start(),
                            "Round currency to one decimal place when 2+ decimals present",
                            context,
                            f"Change '${match.group(3)}' to '${rounded}'"
                        )
    
    def rule_5_google_highlight_urls(self, lines: List[str]) -> None:
        """Rule 5: Flag Google text highlight URLs containing '#:~:'."""
        highlight_pattern = re.compile(r'\[([^\]]+)\]\(([^)]*#:~:[^)]*)\)')
        
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            for match in highlight_pattern.finditer(line):
                context = line[max(0, match.start()-10):match.end()+10]
                self._add_violation(
                    "R005", "Google Highlight URLs",
                    line_num, match.start(),
                    "Remove Google text highlight from URL",
                    context,
                    f"Clean URL: remove '#:~:' portion from {match.group(2)}"
                )
    
    def rule_6_hyperlink_length(self, lines: List[str]) -> None:
        """Rule 6: Hyperlinks should only contain 1-3 words, except after 'Source: '."""
        link_pattern = re.compile(r'(Source:\s*)?\[([^\]]+)\]\([^)]+\)', re.IGNORECASE)
        
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            for match in link_pattern.finditer(line):
                is_source_link = match.group(1) is not None  # Check if preceded by "Source: "
                link_text = match.group(2)
                word_count = len(link_text.split())
                
                if word_count > 3 and not is_source_link:
                    context = line[max(0, match.start()-10):match.end()+10]
                    self._add_violation(
                        "R006", "Hyperlink Length",
                        line_num, match.start(),
                        f"Hyperlink text too long ({word_count} words) - should be 1-3 words",
                        context,
                        f"Shorten '{link_text}' to 1-3 key words"
                    )
    
    def rule_7_banned_words(self, lines: List[str]) -> None:
        """Rule 7: Flag banned marketing/subjective words and phrases, excluding URLs."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            # Remove URLs from the line before checking for banned words
            # Pattern to match markdown links and standalone URLs
            url_pattern = re.compile(r'\[([^\]]*)\]\([^)]+\)|https?://[^\s\)]+')
            line_without_urls = url_pattern.sub('', line)
            
            line_lower = line_without_urls.lower()
            
            # Check banned words (but find positions in original line)
            words = re.findall(r'\b\w+\b', line_lower)
            for word in words:
                if word in self.banned_words:
                    # Find the word in the original line (not URL-stripped version)
                    word_pattern = re.compile(r'\b' + re.escape(word) + r'\b', re.IGNORECASE)
                    for match in word_pattern.finditer(line):
                        # Check if this match is within a URL
                        is_in_url = False
                        for url_match in url_pattern.finditer(line):
                            if url_match.start() <= match.start() <= url_match.end():
                                is_in_url = True
                                break
                        
                        if not is_in_url:
                            context = line[max(0, match.start()-15):match.end()+15]
                            self._add_violation(
                                "R007a", "Banned Words",
                                line_num, match.start(),
                                f"Avoid subjective/marketing word: '{match.group()}'",
                                context,
                                "Replace with objective, specific language"
                            )
            
            # Check banned phrases (also exclude URLs)
            for phrase in self.banned_phrases:
                phrase_pattern = re.compile(r'\b' + re.escape(phrase) + r'\b', re.IGNORECASE)
                for match in phrase_pattern.finditer(line):
                    # Check if this match is within a URL
                    is_in_url = False
                    for url_match in url_pattern.finditer(line):
                        if url_match.start() <= match.start() <= url_match.end():
                            is_in_url = True
                            break
                    
                    if not is_in_url:
                        context = line[max(0, match.start()-15):match.end()+15]
                        self._add_violation(
                            "R007b", "Banned Phrases",
                            line_num, match.start(),
                            f"Avoid vague phrase: '{match.group()}'",
                            context,
                            "Replace with specific, factual language"
                        )
    
    def rule_8_oxford_comma(self, lines: List[str]) -> None:
        """Rule 8: Enforce Oxford comma usage in lists."""
        # Pattern for lists without Oxford comma: "A, B and C" or "A, B or C"
        oxford_pattern = re.compile(r'\b(\w+),\s+(\w+)\s+(and|or)\s+(\w+)\b', re.IGNORECASE)
        
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            for match in oxford_pattern.finditer(line):
                context = line[max(0, match.start()-10):match.end()+10]
                self._add_violation(
                    "R008", "Oxford Comma",
                    line_num, match.start(),
                    "Missing Oxford comma in list",
                    context,
                    f"Change '{match.group(2)} {match.group(3)} {match.group(4)}' to '{match.group(2)}, {match.group(3)} {match.group(4)}'"
                )
    
    def rule_9_cofounder_hyphen(self, lines: List[str]) -> None:
        """Rule 9: Enforce 'co-founder' family words over unhyphenated versions."""
        # Pattern to match cofounder, cofound, cofounded, cofounding, etc.
        cofounder_pattern = re.compile(r'\bco(found(?:er|ed|ing)?)\b', re.IGNORECASE)
        
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            for match in cofounder_pattern.finditer(line):
                unhyphenated_word = match.group(0)  # The full match (cofounder, cofound, etc.)
                suffix = match.group(1)  # The part after "co" (founder, found, founded, etc.)
                hyphenated_word = f"co-{suffix}"
                
                context = line[max(0, match.start()-10):match.end()+10]
                self._add_violation(
                    "R009", "Co-founder Hyphenation",
                    line_num, match.start(),
                    f"Use '{hyphenated_word}' instead of '{unhyphenated_word}'",
                    context,
                    f"Change '{unhyphenated_word}' to '{hyphenated_word}'"
                )
    
    def lint_file(self, file_path: Path) -> List[LintViolation]:
        """
        Perform comprehensive linting on a markdown file.
        
        Args:
            file_path: Path to the markdown file to lint
            
        Returns:
            List of violations found in the file
        """
        self.violations.clear()
        
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                content = file.read()
                lines = content.split('\n')
            
            self.logger.info(f"Linting file: {file_path}")
            
            # Apply all rules
            self.rule_1_dash_spacing(lines)
            self.rule_2_periods_in_quotes(lines)
            self.rule_3_relative_words(lines)
            self.rule_4_number_formatting(lines)
            self.rule_5_google_highlight_urls(lines)
            self.rule_6_hyperlink_length(lines)
            self.rule_7_banned_words(lines)
            self.rule_8_oxford_comma(lines)
            self.rule_9_cofounder_hyphen(lines)
            
            self.logger.info(f"Found {len(self.violations)} violations")
            return self.violations
            
        except Exception as e:
            self.logger.error(f"Error linting file {file_path}: {e}")
            return []
    
    def generate_report(self, file_path: Path) -> str:
        """Generate a formatted linting report."""
        violations = self.lint_file(file_path)
        
        if not violations:
            return f"✅ No linting violations found in {file_path.name}"
        
        report_lines = [
            f"📋 LINTING REPORT: {file_path.name}",
            f"{'='*60}",
            f"Total violations: {len(violations)}",
            ""
        ]
        
        # Group violations by severity
        errors = [v for v in violations if v.severity == "error"]
        warnings = [v for v in violations if v.severity == "warning"]
        
        if errors:
            report_lines.extend([
                f"🚨 ERRORS ({len(errors)}):",
                "-" * 30
            ])
            for violation in errors:
                report_lines.extend([
                    f"Line {violation.line_number}:{violation.column} [{violation.rule_id}] {violation.rule_name}",
                    f"   📍 {violation.message}",
                    f"   📄 Context: ...{violation.context}...",
                    f"   💡 Suggestion: {violation.suggestion}",
                    ""
                ])
        
        if warnings:
            report_lines.extend([
                f"⚠️  WARNINGS ({len(warnings)}):",
                "-" * 30
            ])
            for violation in warnings:
                report_lines.extend([
                    f"Line {violation.line_number}:{violation.column} [{violation.rule_id}] {violation.rule_name}",
                    f"   📍 {violation.message}",
                    f"   📄 Context: ...{violation.context}...",
                    f"   💡 Suggestion: {violation.suggestion}",
                    ""
                ])
        
        return "\n".join(report_lines)


def main():
    """Command-line interface for the markdown linter."""
    parser = argparse.ArgumentParser(
        description="Lint markdown files for research writing standards"
    )
    parser.add_argument(
        "file_path",
        type=str,
        help="Path to the markdown file to lint"
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        help="Output file for the linting report (default: stdout)"
    )
    
    args = parser.parse_args()
    
    file_path = Path(args.file_path)
    if not file_path.exists():
        print(f"❌ Error: File not found: {file_path}")
        return 1
    
    if not file_path.suffix.lower() == '.md':
        print(f"⚠️  Warning: File {file_path} is not a markdown file")
    
    linter = MarkdownLinter()
    report = linter.generate_report(file_path)
    
    if args.output:
        output_path = Path(args.output)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"📄 Report written to: {output_path}")
    else:
        print(report)
    
    return 0


if __name__ == "__main__":
    exit(main())