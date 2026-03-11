"""
General Workflow Handler.

Cross-validation workflow: Mistral processes all pages, Gemini samples
every nth page for quality checking. Problem pages get re-extracted with Gemini.
"""

import time
import logging
from typing import Optional, Dict, List, Set

from src.services.workflows.base_handler import BaseWorkflowHandler
from src.workflows.workflow_types import WorkflowType
from src.models.workflow_models import WorkflowResult, ExtractedSection
from src.services.client_factory import get_client_factory
from src.services.sampling_strategy import get_sample_pages
from src.services.validation.similarity_calculator import SimilarityCalculator
from src.core.error_handling import ExtractionError, APIClientError
from src.core.config import settings
from src.core.constants import CONTENT_SEPARATOR

logger = logging.getLogger(__name__)

DEFAULT_SIMILARITY_THRESHOLD = 0.85


class GeneralHandler(BaseWorkflowHandler):
    """Handler for general-purpose extraction with Mistral + Gemini cross-validation.

    Flow:
        1. Mistral processes ALL pages
        2. Gemini processes sampled pages (every nth, adaptive)
        3. Compare Mistral vs Gemini on sampled pages
        4. If problems detected, re-extract neighboring pages with Gemini
        5. Final output merges best results per page
    """

    def __init__(self):
        super().__init__(WorkflowType.GENERAL)
        self.similarity_calculator = SimilarityCalculator()
        self.similarity_threshold = getattr(
            settings, "GEMINI_SAMPLE_SIMILARITY_THRESHOLD", DEFAULT_SIMILARITY_THRESHOLD
        )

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

            # Step 1: Get page count
            total_pages = await factory.text_extraction.get_page_count(pdf_path)
            sample_pages = get_sample_pages(total_pages)
            logger.info(
                f"General workflow: {total_pages} pages, "
                f"sampling {len(sample_pages)} pages for Gemini"
            )

            # Step 2: Run Mistral on ALL pages
            logger.info("Processing all pages with Mistral")
            mistral_sections = await factory.mistral.process_document(
                pdf_path=pdf_path, query=query
            )
            mistral_by_page = {s.page_number: s for s in mistral_sections}

            # Step 3: Run Gemini on sampled pages
            logger.info(f"Processing {len(sample_pages)} sampled pages with Gemini")
            gemini_by_page: Dict[int, ExtractedSection] = {}
            for page_num in sample_pages:
                mistral_section = mistral_by_page.get(page_num)
                if not mistral_section:
                    continue

                page_text = mistral_section.content
                try:
                    gemini_section = await factory.gemini.extract_page_content(
                        page_data={"text": page_text, "number": page_num},
                        query=query,
                        page_number=page_num,
                    )
                    gemini_by_page[page_num] = gemini_section
                except APIClientError as e:
                    logger.warning(f"Gemini failed for page {page_num}: {e}")

            # Step 4: Compare and detect problems
            problem_pages: Set[int] = set()
            for page_num in sample_pages:
                if page_num not in gemini_by_page:
                    continue

                mistral_content = mistral_by_page[page_num].content
                gemini_content = gemini_by_page[page_num].content

                similarity = self.similarity_calculator.calculate_similarity(
                    mistral_content, gemini_content, method="word_overlap"
                )

                if similarity < self.similarity_threshold:
                    logger.warning(
                        f"Page {page_num}: low similarity {similarity:.3f} "
                        f"(threshold {self.similarity_threshold})"
                    )
                    problem_pages.add(page_num)

            # Step 5: Re-extract neighbors of problem pages with Gemini
            neighbor_pages: Set[int] = set()
            for page_num in problem_pages:
                for neighbor in [page_num - 1, page_num + 1]:
                    if 1 <= neighbor <= total_pages and neighbor not in gemini_by_page:
                        neighbor_pages.add(neighbor)

            if neighbor_pages:
                logger.info(
                    f"Re-extracting {len(neighbor_pages)} neighbor pages with Gemini"
                )
                for page_num in neighbor_pages:
                    mistral_section = mistral_by_page.get(page_num)
                    if not mistral_section:
                        continue
                    try:
                        gemini_section = await factory.gemini.extract_page_content(
                            page_data={"text": mistral_section.content, "number": page_num},
                            query=query,
                            page_number=page_num,
                        )
                        gemini_by_page[page_num] = gemini_section
                        # Check if neighbor is also problematic
                        similarity = self.similarity_calculator.calculate_similarity(
                            mistral_section.content, gemini_section.content, method="word_overlap"
                        )
                        if similarity < self.similarity_threshold:
                            problem_pages.add(page_num)
                    except APIClientError as e:
                        logger.warning(f"Gemini failed for neighbor page {page_num}: {e}")

            # Step 6: Build final output — use Gemini for problem pages, Mistral for rest
            final_sections: List[ExtractedSection] = []
            page_sources: Dict[int, str] = {}

            for page_num in range(1, total_pages + 1):
                if page_num in problem_pages and page_num in gemini_by_page:
                    final_sections.append(gemini_by_page[page_num])
                    page_sources[page_num] = "gemini"
                else:
                    section = mistral_by_page.get(page_num)
                    if section:
                        final_sections.append(section)
                        page_sources[page_num] = "mistral"

            content = CONTENT_SEPARATOR.join([s.content for s in final_sections])

            gemini_used = sum(1 for v in page_sources.values() if v == "gemini")
            metadata = {
                "workflow": self.workflow_type.value,
                "primary_provider": "mistral",
                "validation_provider": "gemini",
                "pages": total_pages,
                "sampled_pages": len(sample_pages),
                "problem_pages": sorted(problem_pages),
                "gemini_pages_used": gemini_used,
                "mistral_pages_used": total_pages - gemini_used,
                "page_sources": page_sources,
                "processing_time_seconds": time.time() - start_time,
            }

            execution_time = time.time() - start_time
            self._log_complete(len(content), metadata, execution_time)

            return WorkflowResult(
                content=content,
                metadata=metadata,
                sections=final_sections,
                validation_report={
                    "sampled_pages": sample_pages,
                    "problem_pages": sorted(problem_pages),
                    "similarity_threshold": self.similarity_threshold,
                },
            )

        except APIClientError:
            raise
        except Exception as e:
            logger.error(f"General workflow failed: {e}", exc_info=True)
            raise ExtractionError(f"General workflow failed: {e}")
