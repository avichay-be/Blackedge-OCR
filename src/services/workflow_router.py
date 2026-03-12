"""
Workflow Router.

This module provides intelligent routing to select the appropriate workflow
based on query keywords and document characteristics.
"""

import logging
from typing import Optional

from src.workflows.workflow_types import WorkflowType

logger = logging.getLogger(__name__)


def get_workflow_type(
    query: str, explicit_workflow: Optional[str] = None
) -> WorkflowType:
    """Determine the appropriate workflow based on query keywords.

    Routing priority:
    1. TABLES - For documents with complex tables/forms
    2. TEXT - For simple text extraction without AI
    3. GENERAL - Default for everything else

    Args:
        query: User query string to analyze for keywords
        explicit_workflow: Optional explicit workflow name (overrides keyword detection)

    Returns:
        WorkflowType enum value

    Raises:
        ValueError: If explicit_workflow is invalid
    """
    if explicit_workflow:
        try:
            workflow_type = WorkflowType.from_string(explicit_workflow)
            logger.info(f"Using explicit workflow: {workflow_type.value}")
            return workflow_type
        except ValueError as e:
            logger.error(f"Invalid explicit workflow: {explicit_workflow}")
            raise ValueError(
                f"Invalid workflow type: {explicit_workflow}. "
                f"Valid options: {[wf.value for wf in WorkflowType]}"
            )

    query_lower = query.lower() if query else ""

    # Priority 1: TABLES (tables/forms/structured)
    tables_keywords = [
        "tables",
        "table extraction",
        "azure di",
        "document intelligence",
        "forms",
        "form",
        "invoice",
        "structured document",
        "layout",
        "smart tables",
    ]
    if any(keyword in query_lower for keyword in tables_keywords):
        logger.info("Routing to TABLES workflow (keyword match)")
        return WorkflowType.TABLES

    # Priority 2: TEXT (simple text, no AI)
    text_keywords = [
        "text extraction",
        "text only",
        "pdfplumber",
        "no ai",
        "raw text",
        "simple extraction",
        "plain text",
    ]
    if any(keyword in query_lower for keyword in text_keywords):
        logger.info("Routing to TEXT workflow (keyword match)")
        return WorkflowType.TEXT

    # Priority 3: GENERAL (default)
    logger.info("Routing to GENERAL workflow (default)")
    return WorkflowType.GENERAL


def get_workflow_description(workflow_type: WorkflowType) -> str:
    """Get a human-readable description of a workflow.

    Args:
        workflow_type: The workflow type to describe

    Returns:
        String description of the workflow
    """
    descriptions = {
        WorkflowType.GENERAL: (
            "General-purpose extraction using Mistral AI with Gemini cross-validation. "
            "Mistral processes all pages, Gemini samples every nth page for quality checking. "
            "Best for most documents with a good balance of speed, cost, and quality."
        ),
        WorkflowType.TABLES: (
            "Table-focused extraction using Azure Document Intelligence with pdfplumber validation. "
            "Both extract independently, results are compared and merged. "
            "Best for documents with complex tables, forms, and structured layouts."
        ),
        WorkflowType.TEXT: (
            "Text-first extraction using pdfplumber with AI fallbacks. "
            "Pages with images are sent to Gemini, problem pages to Mistral. "
            "Best for text-heavy PDFs where AI enhancement is minimal."
        ),
    }

    return descriptions.get(workflow_type, f"Unknown workflow: {workflow_type.value}")


def list_available_workflows() -> dict:
    """List all available workflows with their descriptions.

    Returns:
        Dictionary mapping workflow names to descriptions
    """
    return {
        workflow_type.value: get_workflow_description(workflow_type)
        for workflow_type in WorkflowType
    }
