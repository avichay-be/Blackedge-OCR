"""
Text Extraction Client using pdfplumber.

This client wraps pdfplumber text extraction as a standard client interface,
allowing any workflow to use it like any other AI provider (Mistral, Gemini, etc.).
"""

import time
from typing import List, Dict, Any, Optional, Tuple

from src.services.clients.base_client import BaseDocumentClient
from src.core.logging import get_logger
from src.models.workflow_models import ExtractedSection

logger = get_logger(__name__)

# Minimum character count to consider a page as having meaningful text
MIN_TEXT_LENGTH = 20


class TextExtractionClient(BaseDocumentClient):
    """
    PDF text extraction client using pdfplumber.

    Provides text extraction without AI, plus page metadata
    (image detection, table detection) used by other workflows.
    """

    def __init__(self, timeout: float = 30.0):
        super().__init__(timeout=timeout, provider_name="text_extraction")

    def _validate_credentials(self):
        """Validate that pdfplumber is available."""
        try:
            import pdfplumber  # noqa: F401
        except ImportError:
            from src.core.error_handling import ConfigurationError
            raise ConfigurationError("pdfplumber is required for text extraction")

        logger.debug("pdfplumber available for text extraction")

    async def extract_page_content(
        self, page_data: Dict[str, Any], query: str, page_number: int
    ) -> ExtractedSection:
        """Extract content from pre-loaded page data.

        Args:
            page_data: Dictionary with "text" and optionally "tables" keys
            query: User query (unused for pdfplumber)
            page_number: Page number for tracking

        Returns:
            ExtractedSection with extracted text
        """
        start_time = time.time()
        self._log_extraction_start(page_number)

        text = page_data.get("text", "")
        tables = page_data.get("tables", [])

        if tables:
            table_text = self._format_tables(tables)
            if table_text:
                text += f"\n\n{table_text}"

        extraction_time = time.time() - start_time
        self._log_extraction_complete(page_number, len(text), extraction_time)

        return ExtractedSection(
            page_number=page_number,
            content=text,
            metadata={
                "provider": "text_extraction",
                "extraction_time": extraction_time,
                "char_count": len(text),
                "has_tables": len(tables) > 0,
                "has_images": page_data.get("has_images", False),
                "image_count": page_data.get("image_count", 0),
            },
        )

    async def process_document(
        self, pdf_path: str, query: str, chunk_size: int = 50
    ) -> List[ExtractedSection]:
        """Process entire PDF with pdfplumber.

        Args:
            pdf_path: Path to PDF file
            query: User query (unused)
            chunk_size: Unused, kept for interface compatibility

        Returns:
            List of ExtractedSection, one per page
        """
        sections, _ = await self.extract_with_page_info(pdf_path)
        return sections

    async def extract_with_page_info(
        self, pdf_path: str
    ) -> Tuple[List[ExtractedSection], List[Dict[str, Any]]]:
        """Extract text with detailed per-page metadata.

        Returns both sections and page_info list with image/table detection.

        Args:
            pdf_path: Path to PDF file

        Returns:
            Tuple of (sections, page_info_list) where page_info contains:
                - page_number: int
                - has_images: bool
                - image_count: int
                - has_tables: bool
                - table_count: int
                - has_text: bool (meaningful text present)
                - char_count: int
        """
        import pdfplumber
        from src.core.error_handling import FileProcessingError

        logger.info(f"Extracting text with page info from {pdf_path}")

        try:
            sections = []
            page_info_list = []

            with pdfplumber.open(pdf_path) as pdf:
                total_pages = len(pdf.pages)
                logger.info(f"Document has {total_pages} pages")

                for page_num, page in enumerate(pdf.pages, start=1):
                    text = page.extract_text() or ""
                    tables = page.extract_tables() or []
                    images = page.images or []

                    page_info = {
                        "page_number": page_num,
                        "has_images": len(images) > 0,
                        "image_count": len(images),
                        "has_tables": len(tables) > 0,
                        "table_count": len(tables),
                        "has_text": len(text.strip()) >= MIN_TEXT_LENGTH,
                        "char_count": len(text),
                    }
                    page_info_list.append(page_info)

                    # Build page data for extract_page_content
                    page_data = {
                        "text": text,
                        "tables": tables,
                        "has_images": page_info["has_images"],
                        "image_count": page_info["image_count"],
                    }

                    section = await self.extract_page_content(
                        page_data=page_data, query="", page_number=page_num
                    )
                    sections.append(section)

                    logger.debug(
                        f"Page {page_num}/{total_pages}: "
                        f"{len(text)} chars, {len(tables)} tables, {len(images)} images"
                    )

            logger.info(
                f"Text extraction complete: {total_pages} pages, "
                f"{sum(p['image_count'] for p in page_info_list)} total images"
            )

            return sections, page_info_list

        except FileNotFoundError:
            raise FileProcessingError(f"PDF file not found: {pdf_path}")
        except Exception as e:
            raise FileProcessingError(f"Failed to extract text from PDF: {e}")

    async def get_page_count(self, pdf_path: str) -> int:
        """Get total page count without full extraction.

        Args:
            pdf_path: Path to PDF file

        Returns:
            Total number of pages
        """
        import pdfplumber

        with pdfplumber.open(pdf_path) as pdf:
            return len(pdf.pages)

    async def health_check(self) -> Dict[str, Any]:
        """Check if pdfplumber is available."""
        try:
            import pdfplumber  # noqa: F401
            return {
                "status": "healthy",
                "provider": "text_extraction",
                "latency_ms": 0,
            }
        except ImportError:
            return {
                "status": "unhealthy",
                "provider": "text_extraction",
                "error": "pdfplumber not installed",
            }

    def _format_tables(self, tables: List[List[List[str]]]) -> str:
        """Format extracted tables as markdown-style text.

        Args:
            tables: List of tables from pdfplumber

        Returns:
            Formatted table text
        """
        if not tables:
            return ""

        formatted_tables = []
        for table_idx, table in enumerate(tables, start=1):
            if not table:
                continue

            formatted_rows = []
            for row in table:
                if row:
                    cleaned_row = [str(cell) if cell else "" for cell in row]
                    formatted_rows.append(" | ".join(cleaned_row))

            if formatted_rows:
                table_text = f"TABLE {table_idx}:\n" + "\n".join(formatted_rows)
                formatted_tables.append(table_text)

        return "\n\n".join(formatted_tables) if formatted_tables else ""
