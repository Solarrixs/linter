import re
import argparse
import logging
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass
from enum import Enum
import json


class RuleSeverity(Enum):
    """Enumeration for rule violation severity levels."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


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
    severity: RuleSeverity = RuleSeverity.ERROR


class LintRule:
    """Base class for implementing linting rules with consistent interface."""
    
    def __init__(self, rule_id: str, rule_name: str, severity: RuleSeverity = RuleSeverity.ERROR):
        self.rule_id = rule_id
        self.rule_name = rule_name
        self.severity = severity
    
    def check_line(self, line: str, line_number: int, context: Dict) -> List[LintViolation]:
        """Check a single line for violations. Override in subclasses."""
        raise NotImplementedError


class MarkdownLinter:
    """
    Comprehensive linter for research writing markdown files.
    Enforces standardized writing conventions and formatting rules with optimized performance.
    """
    
    def __init__(self, config_path: Optional[Path] = None):
        """Initialize linter with optimized pattern compilation and configurable rules."""
        self.violations: List[LintViolation] = []
        self.max_violations = 1000  # Prevent memory bloat
        self.max_context_length = 50  # Limit context string size
        
        # Load configuration
        self.config = self._load_configuration(config_path)
        
        # Pre-compile all regex patterns for optimal performance
        self._compile_patterns()
        
        # Configure structured logging
        self.logger = self._setup_logging()
    
    def _load_configuration(self, config_path: Optional[Path]) -> Dict:
        """Load linting configuration from JSON file with fallback to defaults."""
        default_config = {
            "relative_words": [
                'currently', 'recently', 'now', 'lately', 'nowadays', 
                'these days', 'at present', 'presently', 'today', 'last year', 
                'this year', 'last month', 'this month', 'last week', 'this week', 
                'yesterday', 'tomorrow', 'next week', 'next month', 'next year'
            ],
            "banned_words": [
                'revolutionary', 'seamlessly', 'seamless', 'exponential', 
                'exponentially', 'leverage', 'poised', 'boasts', 'unicorn', 
                'our', 'i', 'you', 'ultimately'
            ],
            "banned_phrases": [
                'has been', 'has shown', 'has seen', 'that included', 'as well as'
            ],
            "number_words": {
                "1": "one", "2": "two", "3": "three", "4": "four", "5": "five",
                "6": "six", "7": "seven", "8": "eight", "9": "nine"
            }
        }
        
        if config_path and config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    custom_config = json.load(f)
                    # Merge with defaults
                    default_config.update(custom_config)
            except Exception as e:
                self.logger.warning(f"Failed to load config from {config_path}: {e}")
        
        return default_config
    
    def _compile_patterns(self) -> None:
        """Pre-compile all regex patterns for optimal performance."""
        # Rule 1: Dash spacing patterns
        self.dash_patterns = [
            re.compile(r'(\S)(–|—)(\S)'),  # No spaces: A–A
            re.compile(r'(\S)\s+(–|—)(\S)'),  # Space before only: A –A
            re.compile(r'(\S)(–|—)\s+(\S)')  # Space after only: A– A
        ]
        
        # Rule 2: Period outside quotes and parenthetical periods
        self.period_outside_pattern = re.compile(r'"([^"]*)"\.', re.IGNORECASE)
        self.parenthetical_period_inside = re.compile(r'\([^)]*\.\)', re.IGNORECASE)
        
        # Rule 4: Number formatting patterns
        self.single_digit_pattern = re.compile(r'\b([1-9])(?!\d)', re.IGNORECASE)
        self.thousand_pattern = re.compile(r'\b(\d{1,3}),(\d{3})\b|\b(\d+)k\b')
        self.decimal_pattern = re.compile(r'\b(\d+\.\d{2,})(%)|\$(\d+\.\d{2,})\b')
        
        # Rule 5: Google highlight URLs
        self.highlight_pattern = re.compile(r'\[([^\]]+)\]\(([^)]*#:~:[^)]*)\)')
        
        # Rule 6: Hyperlink patterns
        self.link_pattern = re.compile(r'(Source:\s*)?\[([^\]]+)\]\([^)]+\)', re.IGNORECASE)
        
        # Rule 7: URL removal pattern (cached for reuse)
        self.url_pattern = re.compile(r'\[([^\]]*)\]\([^)]+\)|https?://[^\s\)]+')
        
        # Rule 8: Oxford comma pattern
        self.oxford_pattern = re.compile(r'\b(\w+),\s+(\w+)\s+(and|or)\s+(\w+)\b', re.IGNORECASE)
        
        # Rule 9: Co-founder hyphenation
        self.cofounder_pattern = re.compile(r'\bco(found(?:er|ed|ing)?)\b', re.IGNORECASE)
        
        # New Rule 10: Style corrections patterns
        self.early_stage_pattern = re.compile(r'\bearly stage\b', re.IGNORECASE)
        self.series_pattern = re.compile(r'\bseries\s+([a-z])\b', re.IGNORECASE)
        self.us_pattern = re.compile(r'\bU\.S\.', re.IGNORECASE)
        self.covid_patterns = [
            re.compile(r'\bCOVID\b(?!\-19)', re.IGNORECASE),
            re.compile(r'\bthe pandemic\b', re.IGNORECASE)
        ]
        self.ecommerce_patterns = [
            re.compile(r'\beCommerce\b'),
            re.compile(r'\be-commerce\b', re.IGNORECASE),
            re.compile(r'\bE-commerce\b'),
            re.compile(r'\bE-Commerce\b')
        ]
        self.lidar_patterns = [
            re.compile(r'\bLiDAR\b'),
            re.compile(r'\bLIDAR\b')
        ]
        self.startup_patterns = [
            re.compile(r'\bstart-up\b', re.IGNORECASE),
            re.compile(r'\bstart up\b', re.IGNORECASE)
        ]
        
        # Rule 11: Time format patterns
        self.am_pm_pattern = re.compile(r'\b(\d{1,2}(?::\d{2})?)\s*(AM|PM)\b')
        
        # Rule 12: Possessive patterns - match words ending in s with just apostrophe (not 's)
        self.possessive_s_pattern = re.compile(r'\b(\w+s)\'(?!\s*s\b)', re.IGNORECASE)
        
        # Rule 13: Decades patterns
        self.decades_apostrophe_pattern = re.compile(r'\b((?:19|20)\d0)\'s\b')
        self.short_decades_apostrophe_pattern = re.compile(r'\'(\d0)\'s\b')
        
        # Rule 14: Currency range patterns
        self.currency_range_pattern = re.compile(r'\$(\d+(?:\.\d+)?)\s*(?:million|billion|trillion)?\s*[-–—]\s*\$?(\d+(?:\.\d+)?)\s*(million|billion|trillion)', re.IGNORECASE)
        
        # Code block detection
        self.code_block_marker = re.compile(r'^```')
        
        # Compile word-based patterns from config
        self._compile_word_patterns()
    
    def _compile_word_patterns(self) -> None:
        """Compile word-based patterns from configuration."""
        # Relative words pattern
        relative_words_escaped = [re.escape(word) for word in self.config['relative_words']]
        relative_pattern = r'\b(?:' + '|'.join(relative_words_escaped) + r')\b'
        self.relative_words_pattern = re.compile(relative_pattern, re.IGNORECASE)
        
        # Banned words pattern
        banned_words_escaped = [re.escape(word) for word in self.config['banned_words']]
        banned_words_pattern = r'\b(?:' + '|'.join(banned_words_escaped) + r')\b'
        self.banned_words_pattern = re.compile(banned_words_pattern, re.IGNORECASE)
        
        # Banned phrases patterns
        self.banned_phrases_patterns = [
            re.compile(r'\b' + re.escape(phrase) + r'\b', re.IGNORECASE)
            for phrase in self.config['banned_phrases']
        ]
    
    def _setup_logging(self) -> logging.Logger:
        """Configure structured logging for linter operations."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        return logging.getLogger(__name__)
    
    def _add_violation(self, rule_id: str, rule_name: str, line_num: int, 
                      column: int, message: str, context: str, 
                      suggestion: str = "", severity: RuleSeverity = RuleSeverity.ERROR) -> None:
        """Add a violation with memory management and context truncation."""
        if len(self.violations) >= self.max_violations:
            self.logger.warning(f"Maximum violations ({self.max_violations}) reached, skipping additional violations")
            return
        
        # Truncate context to prevent memory bloat
        if len(context) > self.max_context_length:
            context = context[:self.max_context_length//2] + "..." + context[-self.max_context_length//2:]
        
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
        """Efficiently check if the current line is within a markdown code block."""
        in_code_block = False
        for i in range(line_num):
            if self.code_block_marker.match(lines[i].strip()):
                in_code_block = not in_code_block
        return in_code_block
    
    def _safe_find_position(self, original_line: str, pattern_match: re.Match, 
                           modified_line: str) -> int:
        """Safely find position in original line accounting for URL removal."""
        if len(original_line) == len(modified_line):
            return pattern_match.start()
        
        # Use pattern matching to find the actual position
        original_match = re.search(re.escape(pattern_match.group()), original_line)
        return original_match.start() if original_match else -1
    
    def rule_1_dash_spacing(self, lines: List[str]) -> None:
        """Rule 1: En dashes and em dashes must have spaces around them."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            for i, pattern in enumerate(self.dash_patterns):
                for match in pattern.finditer(line):
                    context = line[max(0, match.start()-10):match.end()+10]
                    
                    # Generate specific suggestions based on pattern type
                    suggestions = [
                        f"Change '{match.group()}' to '{match.group(1)} {match.group(2)} {match.group(3)}'",
                        f"Change '{match.group(1)} {match.group(2)}{match.group(3)}' to '{match.group(1)} {match.group(2)} {match.group(3)}'",
                        f"Change '{match.group(1)}{match.group(2)} {match.group(3)}' to '{match.group(1)} {match.group(2)} {match.group(3)}'"
                    ]
                    
                    self._add_violation(
                        "R001", "Dash Spacing",
                        line_num, match.start(),
                        "En/em dashes must have spaces around them",
                        context,
                        suggestions[i]
                    )
    
    def rule_2_periods_in_quotes(self, lines: List[str]) -> None:
        """Rule 2: Periods should go inside quotation marks."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            for match in self.period_outside_pattern.finditer(line):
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
            
            for match in self.relative_words_pattern.finditer(line):
                context = line[max(0, match.start()-15):match.end()+15]
                self._add_violation(
                    "R003", "Relative Time Words",
                    line_num, match.start(),
                    f"Avoid relative time word '{match.group()}' - use specific dates",
                    context,
                    "Replace with specific timestamp or date",
                    RuleSeverity.WARNING
                )
    
    def rule_4_number_formatting(self, lines: List[str]) -> None:
        """Rule 4: Enforce number formatting standards with optimized single-pass algorithm."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            # Single pass: remove URLs once for all number checks
            line_without_urls = self.url_pattern.sub(' ', line)
            
            # Check single digits (1-9)
            self._check_single_digits(line, line_without_urls, line_num)
            
            # Check thousand notation in original line
            self._check_thousand_notation(line, line_num)
            
            # Check decimal precision in original line
            self._check_decimal_precision(line, line_num)
    
    def _check_single_digits(self, original_line: str, line_without_urls: str, line_num: int) -> None:
        """Check single digit formatting with context-aware exclusions."""
        for match in self.single_digit_pattern.finditer(line_without_urls):
            digit = match.group(1)
            start_pos = match.start()
            
            # Optimized exclusion checks
            if self._should_exclude_digit(line_without_urls, start_pos, match.end(), digit):
                continue
            
            # Find position in original line
            original_pos = self._safe_find_position(original_line, match, line_without_urls)
            if original_pos == -1:
                continue
                
            context = original_line[max(0, original_pos-10):original_pos+10]
            digit_int = int(digit)
            
            self._add_violation(
                "R004a", "Single Digit Numbers",
                line_num, original_pos,
                f"Numbers 1-9 should be spelled out: '{digit}'",
                context,
                f"Change '{digit}' to '{self.config['number_words'][digit]}'"
            )
    
    def _should_exclude_digit(self, line: str, start_pos: int, end_pos: int, digit: str) -> bool:
        """Efficiently check if a digit should be excluded from word conversion."""
        line_len = len(line)
        
        # Check for decimal numbers
        if (start_pos > 0 and line[start_pos-1] == '.') or \
           (end_pos < line_len and line[end_pos] == '.'):
            return True
        
        # Check for currency, percentage, degrees
        if start_pos > 0 and line[start_pos-1] == '$':
            return True
        if end_pos < line_len and line[end_pos] in '%°':
            return True
        
        # Check for ordinals
        if end_pos + 2 < line_len:
            suffix = line[end_pos:end_pos+2].lower()
            if suffix in ['st', 'nd', 'rd', 'th']:
                return True
        
        # Check for ranges
        if end_pos < line_len and line[end_pos:end_pos+1] in ['-', '–', '—']:
            return True
        
        # Context-based exclusions
        context = line[max(0, start_pos-20):min(line_len, end_pos+20)].lower()
        
        # Month names, time words, large units
        exclusion_terms = [
            'january', 'february', 'march', 'april', 'may', 'june',
            'july', 'august', 'september', 'october', 'november', 'december',
            'century', 'decade', 'decades', 'year', 'years',
            'million', 'billion', 'trillion', 'k', '/'
        ]
        
        return any(term in context for term in exclusion_terms)
    
    def _check_thousand_notation(self, line: str, line_num: int) -> None:
        """Check thousand notation formatting."""
        for match in self.thousand_pattern.finditer(line):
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
    
    def _check_decimal_precision(self, line: str, line_num: int) -> None:
        """Check decimal precision formatting."""
        for match in self.decimal_pattern.finditer(line):
            context = line[max(0, match.start()-10):match.end()+10]
            
            if match.group(1):  # Percentage with 2+ decimals
                number = float(match.group(1))
                rounded = round(number, 1)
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
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            for match in self.highlight_pattern.finditer(line):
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
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            for match in self.link_pattern.finditer(line):
                is_source_link = match.group(1) is not None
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
            
            # Check banned words
            for match in self.banned_words_pattern.finditer(line):
                if not self._is_match_in_url(line, match):
                    context = line[max(0, match.start()-15):match.end()+15]
                    self._add_violation(
                        "R007a", "Banned Words",
                        line_num, match.start(),
                        f"Avoid subjective/marketing word: '{match.group()}'",
                        context,
                        "Replace with objective, specific language"
                    )
            
            # Check banned phrases
            for pattern in self.banned_phrases_patterns:
                for match in pattern.finditer(line):
                    if not self._is_match_in_url(line, match):
                        context = line[max(0, match.start()-15):match.end()+15]
                        self._add_violation(
                            "R007b", "Banned Phrases",
                            line_num, match.start(),
                            f"Avoid vague phrase: '{match.group()}'",
                            context,
                            "Replace with specific, factual language"
                        )
    
    def _is_match_in_url(self, line: str, match: re.Match) -> bool:
        """Efficiently check if a match is within a URL."""
        for url_match in self.url_pattern.finditer(line):
            if url_match.start() <= match.start() <= url_match.end():
                return True
        return False
    
    def rule_8_oxford_comma(self, lines: List[str]) -> None:
        """Rule 8: Enforce Oxford comma usage in lists."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            for match in self.oxford_pattern.finditer(line):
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
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
                
            for match in self.cofounder_pattern.finditer(line):
                unhyphenated_word = match.group(0)
                suffix = match.group(1)
                hyphenated_word = f"co-{suffix}"
                
                context = line[max(0, match.start()-10):match.end()+10]
                self._add_violation(
                    "R009", "Co-founder Hyphenation",
                    line_num, match.start(),
                    f"Use '{hyphenated_word}' instead of '{unhyphenated_word}'",
                    context,
                    f"Change '{unhyphenated_word}' to '{hyphenated_word}'"
                )
    
    def rule_10_style_corrections(self, lines: List[str]) -> None:
        """Rule 10: Enforce style corrections for specific terms and phrases."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            # Early stage -> early-stage
            for match in self.early_stage_pattern.finditer(line):
                context = line[max(0, match.start()-10):match.end()+10]
                self._add_violation(
                    "R010a", "Early Stage Hyphenation",
                    line_num, match.start(),
                    "Use 'early-stage' instead of 'early stage'",
                    context,
                    f"Change '{match.group()}' to 'early-stage'"
                )
            
            # Series capitalization (Series A, not series a)
            for match in self.series_pattern.finditer(line):
                series_word = match.group().split()[0]  # Get "series" part
                letter = match.group(1)  # Get the letter part
                
                # Check if series is lowercase OR letter is lowercase
                if series_word.lower() == series_word or letter.islower():
                    context = line[max(0, match.start()-10):match.end()+10]
                    correct_form = f"Series {letter.upper()}"
                    self._add_violation(
                        "R010b", "Series Capitalization", 
                        line_num, match.start(),
                        f"Funding rounds should be capitalized: '{correct_form}'",
                        context,
                        f"Change '{match.group()}' to '{correct_form}'"
                    )
            
            # U.S. -> US
            for match in self.us_pattern.finditer(line):
                context = line[max(0, match.start()-10):match.end()+10]
                self._add_violation(
                    "R010c", "US Abbreviation",
                    line_num, match.start(),
                    "Use 'US' instead of 'U.S.'",
                    context,
                    f"Change '{match.group()}' to 'US'"
                )
            
            # COVID patterns
            for pattern in self.covid_patterns:
                for match in pattern.finditer(line):
                    context = line[max(0, match.start()-10):match.end()+10]
                    self._add_violation(
                        "R010d", "COVID-19 Reference",
                        line_num, match.start(),
                        "Use 'COVID-19' instead of 'COVID' or 'the pandemic'",
                        context,
                        f"Change '{match.group()}' to 'COVID-19'"
                    )
            
            # Ecommerce patterns
            for pattern in self.ecommerce_patterns:
                for match in pattern.finditer(line):
                    context = line[max(0, match.start()-10):match.end()+10]
                    self._add_violation(
                        "R010e", "Ecommerce Spelling",
                        line_num, match.start(),
                        "Use 'ecommerce' (lowercase, no hyphen)",
                        context,
                        f"Change '{match.group()}' to 'ecommerce'"
                    )
            
            # LiDAR patterns
            for pattern in self.lidar_patterns:
                for match in pattern.finditer(line):
                    context = line[max(0, match.start()-10):match.end()+10]
                    self._add_violation(
                        "R010f", "Lidar Spelling",
                        line_num, match.start(),
                        "Use 'lidar' (lowercase)",
                        context,
                        f"Change '{match.group()}' to 'lidar'"
                    )
            
            # Startup patterns
            for pattern in self.startup_patterns:
                for match in pattern.finditer(line):
                    context = line[max(0, match.start()-10):match.end()+10]
                    self._add_violation(
                        "R010g", "Startup Spelling",
                        line_num, match.start(),
                        "Use 'startup' (one word, no hyphen)",
                        context,
                        f"Change '{match.group()}' to 'startup'"
                    )
    
    def rule_11_time_format(self, lines: List[str]) -> None:
        """Rule 11: Enforce lowercase a.m./p.m. format."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            for match in self.am_pm_pattern.finditer(line):
                time_part = match.group(1)
                am_pm_part = match.group(2)
                
                if am_pm_part in ['AM', 'PM']:
                    correct_format = f"{time_part} {'a.m.' if am_pm_part == 'AM' else 'p.m.'}"
                    context = line[max(0, match.start()-10):match.end()+10]
                    self._add_violation(
                        "R011", "Time Format",
                        line_num, match.start(),
                        "Use lowercase 'a.m.' or 'p.m.' with periods",
                        context,
                        f"Change '{match.group()}' to '{correct_format}'"
                    )
    
    def rule_12_possessive_s(self, lines: List[str]) -> None:
        """Rule 12: Possessive of singular noun ending in S - add apostrophe + s."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            for match in self.possessive_s_pattern.finditer(line):
                word = match.group(1)
                context = line[max(0, match.start()-10):match.end()+10]
                self._add_violation(
                    "R012", "Possessive S",
                    line_num, match.start(),
                    f"Add 's' for possessive of singular noun ending in 's'",
                    context,
                    f"Change '{word}'' to '{word}'s'"
                )
    
    def rule_13_decades_apostrophe(self, lines: List[str]) -> None:
        """Rule 13: Decades should not include apostrophes before the s."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            # Full decades like 1990's
            for match in self.decades_apostrophe_pattern.finditer(line):
                decade = match.group(1)
                context = line[max(0, match.start()-10):match.end()+10]
                self._add_violation(
                    "R013a", "Decades Apostrophe",
                    line_num, match.start(),
                    "Decades should not have apostrophes before 's'",
                    context,
                    f"Change '{match.group()}' to '{decade}s'"
                )
            
            # Short decades like '80's
            for match in self.short_decades_apostrophe_pattern.finditer(line):
                decade = match.group(1)
                context = line[max(0, match.start()-10):match.end()+10]
                self._add_violation(
                    "R013b", "Short Decades Apostrophe",
                    line_num, match.start(),
                    "Short decades should not have apostrophes before 's'",
                    context,
                    f"Change '{match.group()}' to ''{decade}s'"
                )
    
    def rule_14_currency_ranges(self, lines: List[str]) -> None:
        """Rule 14: Currency ranges should spell out numbers and repeat currency symbol."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            for match in self.currency_range_pattern.finditer(line):
                first_amount = match.group(1)
                second_amount = match.group(2)
                unit = match.group(3)
                
                # Check if we need to spell out the first amount and repeat $
                context = line[max(0, match.start()-10):match.end()+10]
                
                # Extract just the number part to see if it needs spelling out
                try:
                    first_num = float(first_amount)
                    second_num = float(second_amount)
                    
                    # Only flag if numbers should be spelled out (1-9) and not already spelled
                    needs_correction = False
                    first_spelled = first_amount
                    second_spelled = second_amount
                    
                    if first_amount.isdigit() and 1 <= int(first_amount) <= 9:
                        first_spelled = self.config['number_words'][first_amount]
                        needs_correction = True
                        
                    if second_amount.isdigit() and 1 <= int(second_amount) <= 9:
                        second_spelled = self.config['number_words'][second_amount]
                        needs_correction = True
                    
                    if needs_correction:
                        suggestion = f"${first_spelled} {unit} - ${second_spelled} {unit}"
                        
                        self._add_violation(
                            "R014", "Currency Range Format",
                            line_num, match.start(),
                            "Spell out numbers 1-9 in currency ranges and repeat currency symbol",
                            context,
                            f"Change to '{suggestion}'"
                        )
                except ValueError:
                    continue
    
    def rule_15_parenthetical_periods(self, lines: List[str]) -> None:
        """Rule 15: Periods should go after parenthetical statements, not inside."""
        for line_num, line in enumerate(lines, 1):
            if self._is_in_code_block(line_num - 1, lines):
                continue
            
            for match in self.parenthetical_period_inside.finditer(line):
                # Check if this is at the end of a sentence (followed by space and capital letter or end of line)
                after_paren = line[match.end():match.end()+3]
                if re.match(r'(?:\s+[A-Z]|$)', after_paren):
                    context = line[max(0, match.start()-10):match.end()+10]
                    paren_content = match.group()[1:-1]  # Remove parentheses
                    corrected = f"({paren_content[:-1]})."  # Move period outside
                    
                    self._add_violation(
                        "R015", "Parenthetical Period Placement",
                        line_num, match.start(),
                        "Periods should go after parenthetical statements, not inside",
                        context,
                        f"Change '{match.group()}' to '{corrected}'"
                    )
    
    def lint_file(self, file_path: Path) -> List[LintViolation]:
        """
        Perform comprehensive linting on a markdown file with optimized performance.
        
        Args:
            file_path: Path to the markdown file to lint
            
        Returns:
            List of violations found in the file
            
        Raises:
            FileNotFoundError: If the file doesn't exist
            PermissionError: If file cannot be read
            UnicodeDecodeError: If file encoding is invalid
        """
        self.violations.clear()
        
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        if not file_path.is_file():
            raise ValueError(f"Path is not a file: {file_path}")
        
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                content = file.read()
                
            if not content.strip():
                self.logger.warning(f"File is empty: {file_path}")
                return []
                
            lines = content.split('\n')
            
            self.logger.info(f"Linting file: {file_path} ({len(lines)} lines)")
            
            # Apply all rules with optimized execution
            self._execute_rules(lines)
            
            self.logger.info(f"Found {len(self.violations)} violations")
            return self.violations
            
        except UnicodeDecodeError as e:
            self.logger.error(f"File encoding error in {file_path}: {e}")
            raise
        except PermissionError as e:
            self.logger.error(f"Permission denied reading {file_path}: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error linting file {file_path}: {e}")
            raise
    
    def _execute_rules(self, lines: List[str]) -> None:
        """Execute all linting rules in optimized order."""
        try:
            self.rule_1_dash_spacing(lines)
            self.rule_2_periods_in_quotes(lines)
            self.rule_3_relative_words(lines)
            self.rule_4_number_formatting(lines)
            self.rule_5_google_highlight_urls(lines)
            self.rule_6_hyperlink_length(lines)
            self.rule_7_banned_words(lines)
            self.rule_8_oxford_comma(lines)
            self.rule_9_cofounder_hyphen(lines)
            self.rule_10_style_corrections(lines)
            self.rule_11_time_format(lines)
            self.rule_12_possessive_s(lines)
            self.rule_13_decades_apostrophe(lines)
            self.rule_14_currency_ranges(lines)
            self.rule_15_parenthetical_periods(lines)
        except Exception as e:
            self.logger.error(f"Error executing rules: {e}")
            raise
    
    def generate_report(self, file_path: Path) -> str:
        """Generate a comprehensive formatted linting report with statistics."""
        try:
            violations = self.lint_file(file_path)
        except Exception as e:
            return f"❌ Error generating report for {file_path.name}: {e}"
        
        if not violations:
            return f"✅ No linting violations found in {file_path.name}"
        
        # Generate comprehensive statistics
        stats = self._generate_statistics(violations)
        
        report_lines = [
            f"📋 LINTING REPORT: {file_path.name}",
            f"{'='*60}",
            f"File size: {file_path.stat().st_size:,} bytes",
            f"Total violations: {len(violations)}",
            f"Errors: {stats['error_count']} | Warnings: {stats['warning_count']} | Info: {stats['info_count']}",
            f"Most common rule: {stats['most_common_rule']} ({stats['most_common_count']} violations)",
            ""
        ]
        
        # Group violations by severity with detailed formatting
        for severity in [RuleSeverity.ERROR, RuleSeverity.WARNING, RuleSeverity.INFO]:
            severity_violations = [v for v in violations if v.severity == severity]
            if not severity_violations:
                continue
                
            severity_icon = {"error": "🚨", "warning": "⚠️", "info": "ℹ️"}[severity.value]
            report_lines.extend([
                f"{severity_icon} {severity.value.upper()}S ({len(severity_violations)}):",
                "-" * 40
            ])
            
            for violation in severity_violations:
                report_lines.extend([
                    f"Line {violation.line_number}:{violation.column} [{violation.rule_id}] {violation.rule_name}",
                    f"   📍 {violation.message}",
                    f"   📄 Context: ...{violation.context}...",
                    f"   💡 Suggestion: {violation.suggestion}",
                    ""
                ])
        
        # Add performance metrics
        report_lines.extend([
            "📊 RULE BREAKDOWN:",
            "-" * 30
        ])
        
        for rule_id, count in stats['rule_counts'].items():
            report_lines.append(f"   {rule_id}: {count} violations")
        
        return "\n".join(report_lines)
    
    def _generate_statistics(self, violations: List[LintViolation]) -> Dict:
        """Generate comprehensive statistics for violations."""
        if not violations:
            return {}
        
        # Count by severity
        severity_counts = {severity.value: 0 for severity in RuleSeverity}
        for violation in violations:
            severity_counts[violation.severity.value] += 1
        
        # Count by rule
        rule_counts = {}
        for violation in violations:
            rule_counts[violation.rule_id] = rule_counts.get(violation.rule_id, 0) + 1
        
        # Find most common rule
        most_common_rule = max(rule_counts.items(), key=lambda x: x[1]) if rule_counts else ("None", 0)
        
        return {
            'error_count': severity_counts['error'],
            'warning_count': severity_counts['warning'],
            'info_count': severity_counts['info'],
            'rule_counts': rule_counts,
            'most_common_rule': most_common_rule[0],
            'most_common_count': most_common_rule[1]
        }
    
    def export_violations_json(self, file_path: Path, output_path: Path) -> None:
        """Export violations in JSON format for programmatic processing."""
        violations = self.lint_file(file_path)
        
        violations_data = []
        for violation in violations:
            violations_data.append({
                'rule_id': violation.rule_id,
                'rule_name': violation.rule_name,
                'line_number': violation.line_number,
                'column': violation.column,
                'message': violation.message,
                'context': violation.context,
                'suggestion': violation.suggestion,
                'severity': violation.severity.value
            })
        
        export_data = {
            'file_path': str(file_path),
            'total_violations': len(violations),
            'statistics': self._generate_statistics(violations),
            'violations': violations_data,
            'timestamp': str(Path().stat().st_mtime)  # Current time
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"Violations exported to JSON: {output_path}")


def main():
    """Enhanced command-line interface with comprehensive options."""
    parser = argparse.ArgumentParser(
        description="Advanced markdown linter for research writing standards",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s document.md                          # Basic linting
  %(prog)s document.md -o report.md             # Save report to file
  %(prog)s document.md --json violations.json   # Export JSON data
  %(prog)s document.md --config rules.json      # Use custom rules
        """
    )
    
    parser.add_argument(
        "file_path",
        type=str,
        help="Path to the markdown file to lint"
    )
    
    parser.add_argument(
        "--output", "-o",
        type=str,
        help="Output file for the linting report (default: stdout)"
    )
    
    parser.add_argument(
        "--json",
        type=str,
        help="Export violations as JSON to specified file"
    )
    
    parser.add_argument(
        "--config", "-c",
        type=str,
        help="Path to JSON configuration file for custom rules"
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    # Configure logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Validate input file
    file_path = Path(args.file_path)
    if not file_path.exists():
        print(f"❌ Error: File not found: {file_path}")
        return 1
    
    if not file_path.suffix.lower() == '.md':
        print(f"⚠️  Warning: File {file_path} is not a markdown file")
    
    try:
        # Initialize linter with optional config
        config_path = Path(args.config) if args.config else None
        linter = MarkdownLinter(config_path=config_path)
        
        # Generate report
        report = linter.generate_report(file_path)
        
        # Output report
        if args.output:
            output_path = Path(args.output)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(report)
            print(f"📄 Report written to: {output_path}")
        else:
            print(report)
        
        # Export JSON if requested
        if args.json:
            json_path = Path(args.json)
            linter.export_violations_json(file_path, json_path)
            print(f"📊 JSON data exported to: {json_path}")
        
        # Return appropriate exit code
        return 1 if linter.violations else 0
        
    except Exception as e:
        print(f"❌ Critical error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 2


if __name__ == "__main__":
    exit(main())