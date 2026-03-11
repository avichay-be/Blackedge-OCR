"""
Tables Workflow Handler.

Combines Azure Document Intelligence and pdfplumber (TextExtractionClient)
for optimal table extraction. Both extract independently, then results
are compared and merged.
"""

import time
import logging
from typing import Optional, Dict, List

from src.services.workflows.base_handler import BaseWorkflowHandler
from src.workflows.workflow_types import WorkflowType
from src.models.workflow_models import WorkflowResult, ExtractedSection
from src.services.client_factory import get_client_factory
from src.services.validation.similarity_calculator import SimilarityCalculator
from src.core.error_handling import ExtractionError, APIClientError
from src.core.constants import CONTENT_SEPARATOR

logger = logging.getLogger(__name__)

MERGE_SIMILARITY_THRESHOLD = 0.80


class TablesHandler(BaseWorkflowHandler):
    """Handler for table-heavy documents using Azure DI + pdfplumber.

    Flow:
        1. Azure DI processes full document (layout-aware, table-focused)
        2. TextExtractionClient extracts text + tables via pdfplumber
        3. Compare per-page output using SimilarityCalculator
        4. Merge: prefer Azure DI for layout, validate with pdfplumber data
    """

    def __init__(self):
        super().__init__(WorkflowType.TABLES)
        self.similarity_calculator = SimilarityCalculator()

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

            # Step 1: Run both extractions
            logger.info("Processing document with Azure DI")
            azure_sections = await factory.azure_di.process_document(
                pdf_path=pdf_path, query=query
            )
            azure_by_page = {s.page_number: s for s in azure_sections}

            logger.info("Processing document with TextExtraction (pdfplumber)")
            text_sections = await factory.text_extraction.process_document(
                pdf_path=pdf_path, query=query
            )
            text_by_page = {s.page_number: s for s in text_sections}

            # Step 2: Compare and merge per page
            all_pages = sorted(set(azure_by_page.keys()) | set(text_by_page.keys()))
            final_sections: List[ExtractedSection] = []
            page_sources: Dict[int, str] = {}
            similarity_scores: Dict[int, float] = {}

            for page_num in all_pages:
                azure_section = azure_by_page.get(page_num)
                text_section = text_by_page.get(page_num)

                if azure_section and text_section:
                    # Both available — compare and merge
                    similarity = self.similarity_calculator.calculate_similarity(
                        azure_section.content,
                        text_section.content,
                        method="number_frequency",
                    )
                    similarity_scores[page_num] = similarity

                    if similarity >= MERGE_SIMILARITY_THRESHOLD:
                        # Good agreement — use Azure DI (better layout)
                        final_sections.append(azure_section)
                        page_sources[page_num] = "azure_di"
                    else:
                        # Disagreement — merge both
                        merged = self._merge_page_content(
                            azure_section, text_section, page_num
                        )
                        final_sections.append(merged)
                        page_sources[page_num] = "merged"
                        logger.info(
                            f"Page {page_num}: merged (similarity {similarity:.3f})"
                        )
                elif azure_section:
                    final_sections.append(azure_section)
                    page_sources[page_num] = "azure_di"
                elif text_section:
                    final_sections.append(text_section)
                    page_sources[page_num] = "text_extraction"

            content = CONTENT_SEPARATOR.join([s.content for s in final_sections])

            merged_count = sum(1 for v in page_sources.values() if v == "merged")
            metadata = {
                "workflow": self.workflow_type.value,
                "primary_provider": "azure_di",
                "validation_provider": "text_extraction",
                "pages": len(all_pages),
                "merged_pages": merged_count,
                "page_sources": page_sources,
                "processing_time_seconds": time.time() - start_time,
                "total_tables": sum(
                    s.metadata.get("table_count", 0) for s in azure_sections
                ),
            }

            execution_time = time.time() - start_time
            self._log_complete(len(content), metadata, execution_time)

            return WorkflowResult(
                content=content,
                metadata=metadata,
                sections=final_sections,
                validation_report={
                    "similarity_scores": similarity_scores,
                    "merge_threshold": MERGE_SIMILARITY_THRESHOLD,
                    "page_sources": page_sources,
                },
            )

        except APIClientError:
            raise
        except Exception as e:
            logger.error(f"Tables workflow failed: {e}", exc_info=True)
            raise ExtractionError(f"Tables workflow failed: {e}")

    def _merge_page_content(
        self,
        azure_section: ExtractedSection,
        text_section: ExtractedSection,
        page_number: int,
    ) -> ExtractedSection:
        """Merge Azure DI and pdfplumber content for a page.

        Uses Azure DI as the base (better layout) and appends
        pdfplumber table data as validation reference.

        Args:
            azure_section: Azure DI extraction
            text_section: pdfplumber extraction
            page_number: Page number

        Returns:
            Merged ExtractedSection
        """
        # Use Azure DI content as primary, append pdfplumber tables as reference
        merged_content = azure_section.content

        # If pdfplumber found tables that might have additional data
        text_has_tables = text_section.metadata.get("has_tables", False)
        if text_has_tables:
            merged_content += (
                "\n\n<!-- pdfplumber table validation -->\n"
                + text_section.content
            )

        return ExtractedSection(
            page_number=page_number,
            content=merged_content,
            metadata={
                "provider": "merged",
                "azure_di_length": len(azure_section.content),
                "text_extraction_length": len(text_section.content),
                "merged": True,
            },
        )
