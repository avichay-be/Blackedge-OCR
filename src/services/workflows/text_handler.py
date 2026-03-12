"""
Text Workflow Handler.

pdfplumber-first extraction. Pages with images are sent to Gemini.
Pages with extraction problems fall back to Mistral.
"""

import time
import logging
from typing import Optional, Dict, List

from src.services.workflows.base_handler import BaseWorkflowHandler
from src.workflows.workflow_types import WorkflowType
from src.models.workflow_models import WorkflowResult, ExtractedSection
from src.services.client_factory import get_client_factory
from src.core.error_handling import ExtractionError, APIClientError
from src.core.constants import CONTENT_SEPARATOR

logger = logging.getLogger(__name__)

# Minimum chars to consider a page as having meaningful text
MIN_MEANINGFUL_TEXT = 20


class TextHandler(BaseWorkflowHandler):
    """Handler for text-heavy documents using pdfplumber + AI fallbacks.

    Flow:
        1. TextExtractionClient extracts all text with page info
        2. Pages with images → send to Gemini for vision extraction
        3. Pages with problems (empty/short text) → send to Mistral
        4. Clean pages use pdfplumber output directly
    """

    def __init__(self):
        super().__init__(WorkflowType.TEXT)

    async def execute(
        self,
        pdf_path: str,
        query: str,
        enable_validation: Optional[bool] = None,
    ) -> WorkflowResult:
        start_time = time.time()
        self._log_start(pdf_path, query)

        try:
            factory = get_client_factory()

            # Step 1: Extract all text with page info
            logger.info("Extracting text with pdfplumber (TextExtractionClient)")
            sections, page_info_list = await factory.text_extraction.extract_with_page_info(
                pdf_path
            )
            sections_by_page = {s.page_number: s for s in sections}
            page_info_by_page = {p["page_number"]: p for p in page_info_list}

            # Step 2: Identify pages needing AI assistance
            image_pages: List[int] = []
            problem_pages: List[int] = []

            for info in page_info_list:
                page_num = info["page_number"]
                has_images = info["has_images"]
                has_text = info["has_text"]

                if has_images:
                    image_pages.append(page_num)
                elif not has_text:
                    problem_pages.append(page_num)

            logger.info(
                f"Page analysis: {len(image_pages)} with images, "
                f"{len(problem_pages)} with problems, "
                f"{len(sections) - len(image_pages) - len(problem_pages)} clean"
            )

            # Step 3: Send image pages to Gemini
            page_sources: Dict[int, str] = {}
            for page_num in range(1, len(sections) + 1):
                page_sources[page_num] = "text_extraction"

            if image_pages:
                logger.info(f"Sending {len(image_pages)} image pages to Gemini")
                for page_num in image_pages:
                    section = sections_by_page.get(page_num)
                    if not section:
                        continue
                    try:
                        gemini_section = await factory.gemini.extract_page_content(
                            page_data={
                                "text": section.content,
                                "number": page_num,
                            },
                            query=query or "Extract all content including text from images",
                            page_number=page_num,
                        )
                        sections_by_page[page_num] = gemini_section
                        page_sources[page_num] = "gemini"
                    except APIClientError as e:
                        logger.warning(
                            f"Gemini failed for image page {page_num}: {e}, "
                            f"keeping pdfplumber output"
                        )

            # Step 4: Send problem pages to Mistral
            if problem_pages:
                logger.info(f"Sending {len(problem_pages)} problem pages to Mistral")
                for page_num in problem_pages:
                    section = sections_by_page.get(page_num)
                    if not section:
                        continue
                    try:
                        mistral_section = await factory.mistral.extract_page_content(
                            page_data={
                                "text": section.content,
                                "number": page_num,
                            },
                            query=query or "Extract all text content from this page",
                            page_number=page_num,
                        )
                        # Only replace if Mistral produced more content
                        if len(mistral_section.content) > len(section.content):
                            sections_by_page[page_num] = mistral_section
                            page_sources[page_num] = "mistral"
                    except APIClientError as e:
                        logger.warning(
                            f"Mistral failed for problem page {page_num}: {e}, "
                            f"keeping pdfplumber output"
                        )

            # Step 5: Build final output
            final_sections: List[ExtractedSection] = []
            for page_num in range(1, len(sections) + 1):
                section = sections_by_page.get(page_num)
                if section:
                    final_sections.append(section)

            content = CONTENT_SEPARATOR.join([s.content for s in final_sections])

            gemini_count = sum(1 for v in page_sources.values() if v == "gemini")
            mistral_count = sum(1 for v in page_sources.values() if v == "mistral")
            text_count = sum(1 for v in page_sources.values() if v == "text_extraction")

            metadata = {
                "workflow": self.workflow_type.value,
                "primary_provider": "text_extraction",
                "pages": len(final_sections),
                "text_extraction_pages": text_count,
                "gemini_pages": gemini_count,
                "mistral_pages": mistral_count,
                "image_pages": image_pages,
                "problem_pages": problem_pages,
                "page_sources": page_sources,
                "processing_time_seconds": time.time() - start_time,
                "ai_used": gemini_count > 0 or mistral_count > 0,
            }

            execution_time = time.time() - start_time
            self._log_complete(len(content), metadata, execution_time)

            return WorkflowResult(
                content=content,
                metadata=metadata,
                sections=final_sections,
                validation_report=None,
            )

        except APIClientError:
            raise
        except Exception as e:
            logger.error(f"Text workflow failed: {e}", exc_info=True)
            raise ExtractionError(f"Text workflow failed: {e}")
