import os
import re
import logging
import asyncio
import time
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import tempfile
import json

# Third-party imports with graceful degradation
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # dotenv not installed, fall back to system environment variables
    pass

try:
    from notion_client import Client
    from notion_client.errors import APIErrorCode, APIResponseError
    NOTION_AVAILABLE = True
except ImportError:
    NOTION_AVAILABLE = False
    print("⚠️  Warning: notion-client not installed. Notion functionality will be unavailable.")

try:
    from notion_to_md import NotionToMarkdown
    NOTION_TO_MD_AVAILABLE = True
except ImportError:
    NOTION_TO_MD_AVAILABLE = False
    print("⚠️  Warning: notion-to-md not installed. Markdown conversion will be unavailable.")

# Import the linter for automatic report generation
try:
    from linter import MarkdownLinter
    LINTER_AVAILABLE = True
except ImportError:
    LINTER_AVAILABLE = False
    print("⚠️  Warning: linter.py not found. Linting reports will be skipped.")


class ProcessingStatus(Enum):
    """Enumeration for processing operation status."""
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRY_NEEDED = "retry_needed"


@dataclass
class ProcessingResult:
    """Comprehensive result tracking for processing operations."""
    page_id: str
    status: ProcessingStatus
    title: str = ""
    filename: str = ""
    file_path: Optional[Path] = None
    lint_report_path: Optional[Path] = None
    error_message: str = ""
    processing_time: float = 0.0
    violation_count: int = 0


class NotionAPIError(Exception):
    """Custom exception for Notion API-related errors."""
    def __init__(self, message: str, error_code: Optional[str] = None, retry_after: Optional[int] = None):
        super().__init__(message)
        self.error_code = error_code
        self.retry_after = retry_after


class CircuitBreaker:
    """Circuit breaker pattern for API resilience."""
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 300):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = 0
        self.state = "closed"  # closed, open, half-open
    
    def can_execute(self) -> bool:
        """Check if operation can be executed based on circuit state."""
        if self.state == "closed":
            return True
        elif self.state == "open":
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = "half-open"
                return True
            return False
        else:  # half-open
            return True
    
    def record_success(self) -> None:
        """Record successful operation."""
        self.failure_count = 0
        self.state = "closed"
    
    def record_failure(self) -> None:
        """Record failed operation."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = "open"


class NotionMarkdownProcessor:
    """
    Enhanced batch processor for converting Notion pages to standardized Markdown files.
    Features circuit breaker pattern, exponential backoff, atomic operations, and comprehensive error handling.
    """
    
    def __init__(self, auth_token: Optional[str] = None, output_dir: str = "memos", 
                 config_path: Optional[Path] = None):
        """
        Initialize the Notion Markdown processor with enhanced reliability features.
        
        Args:
            auth_token: Notion API token (if None, attempts to load from environment)
            output_dir: Target directory for markdown output files
            config_path: Optional path to linter configuration file
            
        Raises:
            ValueError: If Notion token is not provided or dependencies missing
            RuntimeError: If output directory cannot be created
        """
        if not NOTION_AVAILABLE or not NOTION_TO_MD_AVAILABLE:
            raise ValueError("Required Notion dependencies not installed. Run: pip install notion-client notion-to-md")
        
        self.auth_token = self._validate_token(auth_token or os.getenv('NOTION_TOKEN'))
        self.output_dir = Path(output_dir)
        self.config_path = config_path
        
        # Initialize Notion clients
        self.notion_client = Client(auth=self.auth_token)
        self.markdown_converter = NotionToMarkdown(self.notion_client)
        
        # Initialize linter if available
        self.linter = MarkdownLinter(config_path=config_path) if LINTER_AVAILABLE else None
        
        # Initialize reliability components
        self.circuit_breaker = CircuitBreaker()
        self.max_retries = 3
        self.base_delay = 1.0  # Base delay for exponential backoff
        
        # Performance tracking
        self.processing_stats = {
            'total_requests': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'rate_limited_requests': 0,
            'total_processing_time': 0.0
        }
        
        # Configure structured logging
        self.logger = self._setup_logging()
        
        self._ensure_output_directory()
    
    def _validate_token(self, token: Optional[str]) -> str:
        """Validate Notion API token format and existence."""
        if not token:
            raise ValueError("Notion API token must be provided via parameter or NOTION_TOKEN environment variable")
        
        # Basic token format validation
        if not token.startswith(('secret_', 'ntn_')):
            self.logger.warning("Token format may be invalid - expected to start with 'secret_' or 'ntn_'")
        
        return token
    
    def _setup_logging(self) -> logging.Logger:
        """Configure comprehensive structured logging."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler(self.output_dir / 'processing.log')
            ]
        )
        return logging.getLogger(__name__)
    
    def _ensure_output_directory(self) -> None:
        """Create output directory with comprehensive error handling."""
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            
            # Create subdirectories for organization
            (self.output_dir / 'reports').mkdir(exist_ok=True)
            (self.output_dir / 'logs').mkdir(exist_ok=True)
            
            self.logger.info(f"Output directory structure ensured: {self.output_dir}")
        except OSError as e:
            raise RuntimeError(f"Failed to create output directory {self.output_dir}: {e}")
    
    def _sanitize_filename(self, title: str) -> str:
        """
        Enhanced filename sanitization with Unicode normalization and collision handling.
        
        Args:
            title: Raw page title from Notion
            
        Returns:
            Filesystem-safe filename without extension
        """
        import unicodedata
        
        # Normalize Unicode characters
        normalized = unicodedata.normalize('NFKD', title)
        
        # Remove invalid filesystem characters and normalize whitespace
        sanitized = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', normalized)
        sanitized = re.sub(r'\s+', '_', sanitized.strip())
        
        # Remove leading/trailing periods and spaces (Windows compatibility)
        sanitized = sanitized.strip('. ')
        
        # Truncate to reasonable length while preserving semantic meaning
        max_length = 200
        if len(sanitized) > max_length:
            # Try to break at word boundary
            truncated = sanitized[:max_length]
            last_underscore = truncated.rfind('_')
            if last_underscore > max_length * 0.75:  # If word boundary is reasonable
                sanitized = truncated[:last_underscore]
            else:
                sanitized = truncated.rstrip('_')
        
        return sanitized or "untitled_page"
    
    async def _exponential_backoff(self, attempt: int, base_delay: float = None) -> None:
        """Implement exponential backoff with jitter for API rate limiting."""
        if base_delay is None:
            base_delay = self.base_delay
            
        # Exponential backoff with jitter
        delay = (base_delay * (2 ** attempt)) + (0.5 * base_delay * (time.time() % 1))
        max_delay = 60.0  # Cap at 60 seconds
        
        delay = min(delay, max_delay)
        self.logger.info(f"Backing off for {delay:.2f} seconds (attempt {attempt + 1})")
        await asyncio.sleep(delay)
    
    async def _api_request_with_retry(self, operation_func, *args, **kwargs):
        """Execute API request with circuit breaker, retry logic, and comprehensive error handling."""
        if not self.circuit_breaker.can_execute():
            raise NotionAPIError("Circuit breaker is open - API temporarily unavailable")
        
        last_exception = None
        
        for attempt in range(self.max_retries):
            try:
                self.processing_stats['total_requests'] += 1
                
                result = operation_func(*args, **kwargs)
                
                # Record success
                self.circuit_breaker.record_success()
                self.processing_stats['successful_requests'] += 1
                
                return result
                
            except APIResponseError as e:
                last_exception = e
                self.processing_stats['failed_requests'] += 1
                
                # Handle specific API errors
                if e.code == APIErrorCode.RateLimited:
                    self.processing_stats['rate_limited_requests'] += 1
                    retry_after = getattr(e, 'retry_after', None) or 60
                    self.logger.warning(f"Rate limited - waiting {retry_after} seconds")
                    await asyncio.sleep(retry_after)
                    continue
                    
                elif e.code in [APIErrorCode.Unauthorized, APIErrorCode.Forbidden]:
                    # Don't retry authentication errors
                    self.circuit_breaker.record_failure()
                    raise NotionAPIError(f"Authentication error: {e}", error_code=e.code)
                    
                elif e.code in [APIErrorCode.InternalServerError, APIErrorCode.ServiceUnavailable]:
                    # Retry server errors with backoff
                    self.circuit_breaker.record_failure()
                    if attempt < self.max_retries - 1:
                        await self._exponential_backoff(attempt)
                        continue
                    
                else:
                    # Don't retry client errors
                    self.circuit_breaker.record_failure()
                    raise NotionAPIError(f"API error: {e}", error_code=e.code)
                    
            except Exception as e:
                last_exception = e
                self.processing_stats['failed_requests'] += 1
                self.circuit_breaker.record_failure()
                
                if attempt < self.max_retries - 1:
                    self.logger.warning(f"Request failed (attempt {attempt + 1}): {e}")
                    await self._exponential_backoff(attempt)
                else:
                    break
        
        # All retries exhausted
        raise NotionAPIError(f"Request failed after {self.max_retries} attempts: {last_exception}")
    
    async def _retrieve_page_title(self, page_id: str) -> str:
        """
        Extract semantic page title from Notion page properties with enhanced error handling.
        
        Args:
            page_id: Notion page identifier
            
        Returns:
            Page title or fallback identifier
            
        Raises:
            NotionAPIError: When page retrieval fails after retries
        """
        async def _get_page():
            return self.notion_client.pages.retrieve(page_id=page_id)
        
        try:
            page_metadata = await self._api_request_with_retry(_get_page)
            properties = page_metadata.get('properties', {})
            
            # Enhanced title extraction with multiple fallback strategies
            title_candidates = ['Name', 'Title', 'title', 'name', 'Page', 'Subject']
            
            for candidate in title_candidates:
                if candidate in properties:
                    title_property = properties[candidate]
                    
                    if title_property.get('type') == 'title':
                        title_segments = title_property.get('title', [])
                        if title_segments:
                            title = ''.join([segment.get('plain_text', '') for segment in title_segments])
                            if title.strip():
                                return title.strip()
                    
                    # Handle other property types that might contain titles
                    elif title_property.get('type') == 'rich_text':
                        rich_text = title_property.get('rich_text', [])
                        if rich_text:
                            title = ''.join([segment.get('plain_text', '') for segment in rich_text])
                            if title.strip():
                                return title.strip()
            
            # Final fallback to page object properties
            page_title = page_metadata.get('url', '').split('/')[-1] if page_metadata.get('url') else None
            if page_title and len(page_title) > 10:  # Reasonable title length
                return page_title.replace('-', '_')
            
            # Ultimate fallback
            self.logger.warning(f"No title property found for page {page_id}, using page ID as filename")
            return f"page_{page_id}"
            
        except NotionAPIError:
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error retrieving title for page {page_id}: {e}")
            return f"page_{page_id}"
    
    async def _convert_page_to_markdown(self, page_id: str) -> Optional[str]:
        """
        Convert individual Notion page to Markdown with enhanced error handling and validation.
        
        Args:
            page_id: Notion page identifier
            
        Returns:
            Markdown content string or None if conversion fails
        """
        async def _convert_page():
            return self.markdown_converter.page_to_markdown(page_id)
        
        try:
            self.logger.info(f"Converting page {page_id} to Markdown")
            
            # Export page as markdown blocks with retry logic
            markdown_blocks = await self._api_request_with_retry(_convert_page)
            
            if not markdown_blocks:
                self.logger.warning(f"No content blocks retrieved for page {page_id}")
                return None
            
            # Convert blocks to string and extract parent content
            markdown_result = self.markdown_converter.to_markdown_string(markdown_blocks)
            
            if isinstance(markdown_result, dict):
                markdown_content = markdown_result.get('parent')
            else:
                markdown_content = str(markdown_result)
            
            if not markdown_content or not markdown_content.strip():
                self.logger.warning(f"Empty content extracted for page {page_id}")
                return None
            
            # Basic content validation
            if len(markdown_content) < 10:  # Suspiciously short content
                self.logger.warning(f"Suspiciously short content for page {page_id}: {len(markdown_content)} characters")
            
            return markdown_content
            
        except NotionAPIError:
            raise
        except Exception as e:
            self.logger.error(f"Markdown conversion failed for page {page_id}: {e}")
            return None
    
    def _write_markdown_file_atomic(self, content: str, filename: str) -> Tuple[bool, Optional[Path]]:
        """
        Write markdown content to file with proper atomic operations and integrity checks.
        
        Args:
            content: Markdown content string
            filename: Target filename without extension
            
        Returns:
            Tuple of (success status, file path if successful)
        """
        try:
            output_path = self.output_dir / f"{filename}.md"
            
            # Use temporary file in same directory for atomic operation
            with tempfile.NamedTemporaryFile(
                mode='w', 
                encoding='utf-8', 
                dir=self.output_dir, 
                prefix=f".{filename}_", 
                suffix=".tmp",
                delete=False
            ) as temp_file:
                temp_path = Path(temp_file.name)
                
                # Write content
                temp_file.write(content)
                temp_file.flush()
                
                # Force write to disk
                os.fsync(temp_file.fileno())
            
            # Verify written content
            with open(temp_path, 'r', encoding='utf-8') as verify_file:
                written_content = verify_file.read()
                if written_content != content:
                    raise RuntimeError("Content verification failed after write")
            
            # Atomic rename operation
            temp_path.replace(output_path)
            
            self.logger.info(f"Successfully wrote markdown file: {output_path}")
            return True, output_path
            
        except Exception as e:
            self.logger.error(f"Failed to write markdown file {filename}: {e}")
            
            # Clean up temporary file if it exists
            try:
                if 'temp_path' in locals() and temp_path.exists():
                    temp_path.unlink()
            except Exception as cleanup_error:
                self.logger.error(f"Failed to clean up temporary file: {cleanup_error}")
            
            return False, None
    
    async def _generate_lint_report(self, markdown_path: Path, filename: str) -> Tuple[bool, Optional[Path], int]:
        """
        Generate a comprehensive linting report for the created markdown file.
        
        Args:
            markdown_path: Path to the markdown file to lint
            filename: Base filename for the report
            
        Returns:
            Tuple of (success status, report path if successful, violation count)
        """
        if not self.linter:
            self.logger.warning("Linter not available, skipping lint report generation")
            return False, None, 0
        
        try:
            # Generate lint report
            report_content = self.linter.generate_report(markdown_path)
            violation_count = len(self.linter.violations)
            
            # Create report filename with timestamp for uniqueness
            timestamp = int(time.time())
            report_filename = f"{filename}_lint_report_{timestamp}.md"
            report_path = self.output_dir / 'reports' / report_filename
            
            # Ensure reports directory exists
            report_path.parent.mkdir(exist_ok=True)
            
            # Write report with atomic operation
            with tempfile.NamedTemporaryFile(
                mode='w',
                encoding='utf-8',
                dir=report_path.parent,
                prefix=f".{report_filename}_",
                suffix=".tmp",
                delete=False
            ) as temp_file:
                temp_path = Path(temp_file.name)
                temp_file.write(report_content)
                temp_file.flush()
                os.fsync(temp_file.fileno())
            
            # Atomic rename
            temp_path.replace(report_path)
            
            if violation_count > 0:
                self.logger.info(f"Generated lint report with {violation_count} violations: {report_path}")
            else:
                self.logger.info(f"Generated clean lint report (no violations): {report_path}")
            
            return True, report_path, violation_count
            
        except Exception as e:
            self.logger.error(f"Failed to generate lint report for {filename}: {e}")
            return False, None, 0
    
    async def process_single_page(self, page_id: str) -> ProcessingResult:
        """
        Process a single Notion page through the complete pipeline with comprehensive tracking.
        
        Args:
            page_id: Notion page identifier
            
        Returns:
            ProcessingResult with detailed outcome information
        """
        start_time = time.time()
        result = ProcessingResult(page_id=page_id, status=ProcessingStatus.FAILED)
        
        try:
            # Validate page ID format
            if not self._validate_page_id(page_id):
                result.error_message = f"Invalid page ID format: {page_id}"
                return result
            
            # Retrieve semantic page title
            result.title = await self._retrieve_page_title(page_id)
            result.filename = self._sanitize_filename(result.title)
            
            # Convert page to markdown
            markdown_content = await self._convert_page_to_markdown(page_id)
            if not markdown_content:
                result.error_message = "Failed to convert page to markdown"
                return result
            
            # Write to filesystem with atomic operations
            write_success, markdown_path = self._write_markdown_file_atomic(
                markdown_content, result.filename
            )
            if not write_success:
                result.error_message = "Failed to write markdown file"
                return result
            
            result.file_path = markdown_path
            
            # Generate lint report
            lint_success, lint_report_path, violation_count = await self._generate_lint_report(
                markdown_path, result.filename
            )
            
            if lint_success:
                result.lint_report_path = lint_report_path
                result.violation_count = violation_count
            
            result.status = ProcessingStatus.SUCCESS
            
        except NotionAPIError as e:
            result.error_message = f"Notion API error: {e}"
            if e.error_code in [APIErrorCode.RateLimited]:
                result.status = ProcessingStatus.RETRY_NEEDED
        except Exception as e:
            result.error_message = f"Unexpected error: {e}"
            self.logger.error(f"Complete processing failed for page {page_id}: {e}")
        finally:
            result.processing_time = time.time() - start_time
        
        return result
    
    def _validate_page_id(self, page_id: str) -> bool:
        """Validate Notion page ID format to prevent injection attacks."""
        # Basic validation: should be alphanumeric with hyphens, 32 chars
        page_id_clean = page_id.replace('-', '')
        return len(page_id_clean) == 32 and page_id_clean.isalnum()
    
    async def process_batch_pages(self, page_ids: List[str], 
                                batch_size: int = 5, 
                                progress_callback: Optional[callable] = None) -> Dict[str, ProcessingResult]:
        """
        Batch process multiple Notion pages with concurrency control and comprehensive tracking.
        
        Args:
            page_ids: List of Notion page identifiers
            batch_size: Number of pages to process concurrently
            progress_callback: Optional callback for progress updates
            
        Returns:
            Dictionary mapping page_id to ProcessingResult
        """
        if not page_ids:
            self.logger.warning("No page IDs provided for batch processing")
            return {}
        
        # Validate all page IDs first
        valid_page_ids = []
        for page_id in page_ids:
            if self._validate_page_id(page_id):
                valid_page_ids.append(page_id)
            else:
                self.logger.warning(f"Skipping invalid page ID: {page_id}")
        
        if not valid_page_ids:
            self.logger.error("No valid page IDs provided")
            return {}
        
        self.logger.info(f"Starting batch processing of {len(valid_page_ids)} pages (batch size: {batch_size})")
        
        results = {}
        start_time = time.time()
        
        # Process in batches to avoid overwhelming the API
        for i in range(0, len(valid_page_ids), batch_size):
            batch = valid_page_ids[i:i + batch_size]
            
            self.logger.info(f"Processing batch {i//batch_size + 1}/{(len(valid_page_ids)-1)//batch_size + 1}")
            
            # Process batch concurrently
            batch_tasks = [self.process_single_page(page_id) for page_id in batch]
            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
            
            # Process results
            for page_id, result in zip(batch, batch_results):
                if isinstance(result, Exception):
                    results[page_id] = ProcessingResult(
                        page_id=page_id,
                        status=ProcessingStatus.FAILED,
                        error_message=f"Batch processing error: {result}"
                    )
                else:
                    results[page_id] = result
                
                # Call progress callback if provided
                if progress_callback:
                    progress_callback(len(results), len(valid_page_ids), result)
            
            # Brief pause between batches to be respectful to API
            if i + batch_size < len(valid_page_ids):
                await asyncio.sleep(1.0)
        
        # Generate comprehensive summary
        total_time = time.time() - start_time
        self._log_batch_summary(results, total_time)
        
        return results
    
    def _log_batch_summary(self, results: Dict[str, ProcessingResult], total_time: float) -> None:
        """Generate comprehensive batch processing summary."""
        successful = sum(1 for r in results.values() if r.status == ProcessingStatus.SUCCESS)
        failed = sum(1 for r in results.values() if r.status == ProcessingStatus.FAILED)
        retry_needed = sum(1 for r in results.values() if r.status == ProcessingStatus.RETRY_NEEDED)
        
        total_violations = sum(r.violation_count for r in results.values())
        avg_processing_time = sum(r.processing_time for r in results.values()) / len(results) if results else 0
        
        self.logger.info(f"Batch processing completed in {total_time:.2f}s:")
        self.logger.info(f"  ✅ Successful: {successful}/{len(results)} pages")
        self.logger.info(f"  ❌ Failed: {failed}/{len(results)} pages")
        self.logger.info(f"  🔄 Retry needed: {retry_needed}/{len(results)} pages")
        self.logger.info(f"  📝 Total violations: {total_violations}")
        self.logger.info(f"  ⏱️  Average processing time: {avg_processing_time:.2f}s")
        self.logger.info(f"  📊 API stats: {self.processing_stats}")
    
    def export_processing_report(self, results: Dict[str, ProcessingResult], 
                               output_path: Optional[Path] = None) -> Path:
        """Export comprehensive processing report in JSON format."""
        if output_path is None:
            timestamp = int(time.time())
            output_path = self.output_dir / 'logs' / f"processing_report_{timestamp}.json"
        
        # Ensure directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Prepare export data
        export_data = {
            'timestamp': timestamp,
            'total_pages': len(results),
            'processing_stats': self.processing_stats,
            'results': []
        }
        
        for page_id, result in results.items():
            export_data['results'].append({
                'page_id': result.page_id,
                'status': result.status.value,
                'title': result.title,
                'filename': result.filename,
                'file_path': str(result.file_path) if result.file_path else None,
                'lint_report_path': str(result.lint_report_path) if result.lint_report_path else None,
                'error_message': result.error_message,
                'processing_time': result.processing_time,
                'violation_count': result.violation_count
            })
        
        # Write report atomically
        with tempfile.NamedTemporaryFile(
            mode='w',
            encoding='utf-8',
            dir=output_path.parent,
            prefix=f".{output_path.name}_",
            suffix=".tmp",
            delete=False
        ) as temp_file:
            temp_path = Path(temp_file.name)
            json.dump(export_data, temp_file, indent=2, ensure_ascii=False)
            temp_file.flush()
            os.fsync(temp_file.fileno())
        
        temp_path.replace(output_path)
        
        self.logger.info(f"Processing report exported to: {output_path}")
        return output_path


async def main():
    """
    Enhanced demonstration of batch processing workflow with comprehensive error handling and reporting.
    """
    # Configure page IDs for batch processing
    page_ids = [
        "23e406cbe414805bb2c8ff07114375b3",
        "23f406cbe4148082974ded6e3da127c0",
        # Add additional page IDs here
        # "page_id_2",
        # "page_id_3",
    ]
    
    try:
        # Initialize processor with environment-based token
        processor = NotionMarkdownProcessor(
            output_dir="memos",
            config_path=None  # Optional: Path("linter_config.json")
        )
        
        # Define progress callback
        def progress_callback(completed: int, total: int, result: ProcessingResult):
            status_icon = {"success": "✅", "failed": "❌", "retry_needed": "🔄", "skipped": "⏭️"}
            icon = status_icon.get(result.status.value, "❓")
            print(f"{icon} [{completed}/{total}] {result.title or result.page_id} "
                  f"({result.processing_time:.2f}s)")
            if result.violation_count > 0:
                print(f"    📝 {result.violation_count} linting violations found")
        
        # Process pages in batch with progress tracking
        print(f"\n🚀 Starting batch processing of {len(page_ids)} pages...")
        results = await processor.process_batch_pages(
            page_ids, 
            batch_size=3,
            progress_callback=progress_callback
        )
        
        # Export detailed processing report
        report_path = processor.export_processing_report(results)
        
        # Display comprehensive summary
        successful_pages = [r for r in results.values() if r.status == ProcessingStatus.SUCCESS]
        failed_pages = [r for r in results.values() if r.status == ProcessingStatus.FAILED]
        retry_needed_pages = [r for r in results.values() if r.status == ProcessingStatus.RETRY_NEEDED]
        
        print(f"\n📋 PROCESSING SUMMARY:")
        print(f"{'='*60}")
        print(f"✅ Successfully processed: {len(successful_pages)} pages")
        print(f"📄 Markdown files created in: memos/")
        
        if LINTER_AVAILABLE:
            total_violations = sum(r.violation_count for r in successful_pages)
            print(f"📝 Lint reports generated: memos/reports/")
            print(f"📊 Total violations found: {total_violations}")
        else:
            print(f"⚠️  Linting skipped (linter.py not found)")
        
        if failed_pages:
            print(f"❌ Failed to process: {len(failed_pages)} pages")
            for failed in failed_pages[:3]:  # Show first 3 failures
                print(f"   • {failed.page_id}: {failed.error_message}")
            if len(failed_pages) > 3:
                print(f"   • ... and {len(failed_pages) - 3} more")
        
        if retry_needed_pages:
            print(f"🔄 Pages needing retry: {len(retry_needed_pages)}")
            retry_page_ids = [r.page_id for r in retry_needed_pages]
            print(f"   Retry these page IDs: {retry_page_ids}")
        
        if successful_pages:
            print(f"\n💡 Next steps:")
            print(f"   1. Review markdown files in memos/ folder")
            if LINTER_AVAILABLE:
                print(f"   2. Check lint reports in memos/reports/ for writing improvements")
                print(f"   3. Address any violations found in lint reports")
            print(f"   4. Review detailed processing report: {report_path}")
        
        # Return appropriate exit code
        if failed_pages and not successful_pages:
            return 2  # All failed
        elif failed_pages:
            return 1  # Partial success
        else:
            return 0  # All successful
        
    except ValueError as e:
        print(f"❌ Configuration error: {e}")
        return 3
    except Exception as e:
        print(f"❌ Critical error in batch processing: {e}")
        import traceback
        traceback.print_exc()
        return 4


def sync_main():
    """Synchronous wrapper for the async main function."""
    try:
        return asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⚠️  Processing interrupted by user")
        return 130
    except Exception as e:
        print(f"❌ Critical error: {e}")
        return 5


if __name__ == "__main__":
    exit(sync_main())