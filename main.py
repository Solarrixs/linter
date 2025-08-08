import os
import re
import logging
from pathlib import Path
from typing import List, Dict, Optional
from notion_client import Client
from notion_to_md import NotionToMarkdown

# Load environment variables from .env file if present
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # dotenv not installed, fall back to system environment variables
    pass

# Import the linter for automatic report generation
try:
    from linter import MarkdownLinter
    LINTER_AVAILABLE = True
except ImportError:
    LINTER_AVAILABLE = False
    print("⚠️  Warning: linter.py not found. Linting reports will be skipped.")


class NotionMarkdownProcessor:
    """
    A comprehensive batch processor for converting Notion pages to standardized Markdown files.
    Implements secure configuration management, robust error handling, and semantic file naming.
    """
    
    def __init__(self, auth_token: Optional[str] = None, output_dir: str = "memos"):
        """
        Initialize the Notion Markdown processor with secure token handling.
        
        Args:
            auth_token: Notion API token (if None, attempts to load from environment)
            output_dir: Target directory for markdown output files
        """
        self.auth_token = auth_token or os.getenv('NOTION_TOKEN')
        if not self.auth_token:
            raise ValueError("Notion API token must be provided via parameter or NOTION_TOKEN environment variable")
        
        self.output_dir = Path(output_dir)
        self.notion_client = Client(auth=self.auth_token)
        self.markdown_converter = NotionToMarkdown(self.notion_client)
        
        # Initialize linter if available
        self.linter = MarkdownLinter() if LINTER_AVAILABLE else None
        
        # Configure structured logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
        
        self._ensure_output_directory()
    
    def _ensure_output_directory(self) -> None:
        """Create output directory with proper error handling."""
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            self.logger.info(f"Output directory ensured: {self.output_dir}")
        except OSError as e:
            raise RuntimeError(f"Failed to create output directory {self.output_dir}: {e}")
    
    def _sanitize_filename(self, title: str) -> str:
        """
        Sanitize page title for filesystem compatibility using Unicode normalization.
        
        Args:
            title: Raw page title from Notion
            
        Returns:
            Filesystem-safe filename without extension
        """
        # Remove invalid filesystem characters and normalize whitespace
        sanitized = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', title)
        sanitized = re.sub(r'\s+', '_', sanitized.strip())
        
        # Truncate to reasonable length while preserving semantic meaning
        max_length = 200
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length].rstrip('_')
        
        return sanitized or "untitled_page"
    
    def _retrieve_page_title(self, page_id: str) -> str:
        """
        Extract semantic page title from Notion page properties.
        
        Args:
            page_id: Notion page identifier
            
        Returns:
            Page title or fallback identifier
            
        Raises:
            NotionAPIError: When page retrieval fails
        """
        try:
            page_metadata = self.notion_client.pages.retrieve(page_id=page_id)
            properties = page_metadata.get('properties', {})
            
            # Search for title property across common naming conventions
            title_candidates = ['Name', 'Title', 'title', 'name']
            
            for candidate in title_candidates:
                if candidate in properties:
                    title_property = properties[candidate]
                    if title_property.get('type') == 'title':
                        title_segments = title_property.get('title', [])
                        if title_segments:
                            return ''.join([segment.get('plain_text', '') for segment in title_segments])
            
            # Fallback to page_id if no title property found
            self.logger.warning(f"No title property found for page {page_id}, using page ID as filename")
            return f"page_{page_id}"
            
        except Exception as e:
            self.logger.error(f"Failed to retrieve title for page {page_id}: {e}")
            return f"page_{page_id}"
    
    def _convert_page_to_markdown(self, page_id: str) -> Optional[str]:
        """
        Convert individual Notion page to Markdown with comprehensive error handling.
        
        Args:
            page_id: Notion page identifier
            
        Returns:
            Markdown content string or None if conversion fails
        """
        try:
            self.logger.info(f"Converting page {page_id} to Markdown")
            
            # Export page as markdown blocks
            markdown_blocks = self.markdown_converter.page_to_markdown(page_id)
            
            # Convert blocks to string and extract parent content
            markdown_result = self.markdown_converter.to_markdown_string(markdown_blocks)
            markdown_content = markdown_result.get('parent')
            
            if not markdown_content:
                self.logger.warning(f"Empty content extracted for page {page_id}")
                return None
                
            return markdown_content
            
        except Exception as e:
            self.logger.error(f"Markdown conversion failed for page {page_id}: {e}")
            return None
    
    def _write_markdown_file(self, content: str, filename: str) -> tuple[bool, Optional[Path]]:
        """
        Write markdown content to file with atomic operations and error handling.
        
        Args:
            content: Markdown content string
            filename: Target filename without extension
            
        Returns:
            Tuple of (success status, file path if successful)
        """
        try:
            output_path = self.output_dir / f"{filename}.md"
            
            # Atomic write operation using temporary file
            temp_path = output_path.with_suffix('.tmp')
            
            with open(temp_path, 'w', encoding='utf-8') as file:
                file.write(content)
            
            # Atomic rename after successful write
            temp_path.rename(output_path)
            
            self.logger.info(f"Successfully wrote markdown file: {output_path}")
            return True, output_path
            
        except Exception as e:
            self.logger.error(f"Failed to write markdown file {filename}: {e}")
            return False, None
    
    def _generate_lint_report(self, markdown_path: Path, filename: str) -> bool:
        """
        Generate a linting report for the created markdown file.
        
        Args:
            markdown_path: Path to the markdown file to lint
            filename: Base filename for the report
            
        Returns:
            Success status of report generation
        """
        if not self.linter:
            self.logger.warning("Linter not available, skipping lint report generation")
            return False
            
        try:
            # Generate lint report
            report_content = self.linter.generate_report(markdown_path)
            
            # Create report filename
            report_filename = f"{filename}_lint_report.md"
            report_path = self.output_dir / report_filename
            
            # Write report to file
            with open(report_path, 'w', encoding='utf-8') as file:
                file.write(report_content)
            
            violations_count = len(self.linter.violations)
            if violations_count > 0:
                self.logger.info(f"Generated lint report with {violations_count} violations: {report_path}")
            else:
                self.logger.info(f"Generated clean lint report (no violations): {report_path}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to generate lint report for {filename}: {e}")
            return False

    def process_single_page(self, page_id: str) -> bool:
        """
        Process a single Notion page through the complete pipeline including linting.
        
        Args:
            page_id: Notion page identifier
            
        Returns:
            Success status of complete processing pipeline
        """
        try:
            # Retrieve semantic page title
            page_title = self._retrieve_page_title(page_id)
            sanitized_filename = self._sanitize_filename(page_title)
            
            # Convert page to markdown
            markdown_content = self._convert_page_to_markdown(page_id)
            if not markdown_content:
                return False
            
            # Write to filesystem
            write_success, markdown_path = self._write_markdown_file(markdown_content, sanitized_filename)
            if not write_success:
                return False
            
            # Generate lint report automatically
            self._generate_lint_report(markdown_path, sanitized_filename)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Complete processing failed for page {page_id}: {e}")
            return False
    
    def process_batch_pages(self, page_ids: List[str]) -> Dict[str, bool]:
        """
        Batch process multiple Notion pages with comprehensive error tracking and automatic linting.
        
        Args:
            page_ids: List of Notion page identifiers
            
        Returns:
            Dictionary mapping page_id to processing success status
        """
        if not page_ids:
            self.logger.warning("No page IDs provided for batch processing")
            return {}
        
        self.logger.info(f"Starting batch processing of {len(page_ids)} pages")
        
        results = {}
        successful_count = 0
        total_violations = 0
        
        for i, page_id in enumerate(page_ids, 1):
            self.logger.info(f"Processing page {i}/{len(page_ids)}: {page_id}")
            
            success = self.process_single_page(page_id)
            results[page_id] = success
            
            if success:
                successful_count += 1
                # Track violations if linter is available
                if self.linter and hasattr(self.linter, 'violations'):
                    total_violations += len(self.linter.violations)
        
        # Summary logging
        self.logger.info(f"Batch processing completed: {successful_count}/{len(page_ids)} pages successful")
        if self.linter and total_violations > 0:
            self.logger.info(f"Total linting violations across all files: {total_violations}")
        
        return results


def main():
    """
    Demonstration of batch processing workflow with configurable page IDs and automatic linting.
    """
    # Configure page IDs for batch processing
    # Replace with your actual Notion page IDs
    page_ids = [
        "23e406cbe414805bb2c8ff07114375b3",
        "23f406cbe4148082974ded6e3da127c0",
        # Add additional page IDs here
        # "page_id_2",
        # "page_id_3",
    ]
    
    try:
        # Initialize processor with environment-based token
        processor = NotionMarkdownProcessor(output_dir="memos")
        
        # Process pages in batch
        results = processor.process_batch_pages(page_ids)
        
        # Display processing summary
        successful_pages = [page_id for page_id, success in results.items() if success]
        failed_pages = [page_id for page_id, success in results.items() if not success]
        
        print(f"\n📋 PROCESSING SUMMARY:")
        print(f"{'='*50}")
        print(f"✅ Successfully processed: {len(successful_pages)} pages")
        print(f"📄 Markdown files created in: memos/")
        
        if LINTER_AVAILABLE:
            print(f"📝 Lint reports generated for each file")
            print(f"📍 Report format: memos/FILENAME_lint_report.md")
        else:
            print(f"⚠️  Linting skipped (linter.py not found)")
        
        if failed_pages:
            print(f"❌ Failed to process: {len(failed_pages)} pages")
            print(f"Failed page IDs: {failed_pages}")
        
        if successful_pages and LINTER_AVAILABLE:
            print(f"\n💡 Next steps:")
            print(f"   1. Review markdown files in memos/ folder")
            print(f"   2. Check lint reports for writing improvements")
            print(f"   3. Address any violations found in lint reports")
        
    except Exception as e:
        print(f"❌ Critical error in batch processing: {e}")


if __name__ == "__main__":
    main()