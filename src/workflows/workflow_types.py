"""
Workflow Types Enumeration.

This module defines the available extraction workflows (strategies) for the system.
Each workflow represents a different approach to extracting content from PDFs.
"""

from enum import Enum


class WorkflowType(Enum):
    """Available extraction workflows.

    Each workflow combines multiple providers for optimal results:
    - GENERAL: Mistral (all pages) + Gemini (nth-page sampling) cross-validation
    - TABLES: Azure Document Intelligence + pdfplumber compare & merge
    - TEXT: pdfplumber text extraction + Gemini for images + Mistral fallback
    """

    GENERAL = "general"
    TABLES = "tables"
    TEXT = "text"

    @classmethod
    def from_string(cls, workflow_str: str) -> "WorkflowType":
        """Convert string to WorkflowType enum.

        Args:
            workflow_str: String representation of workflow type

        Returns:
            WorkflowType enum value

        Raises:
            ValueError: If workflow string is not recognized
        """
        workflow_str = workflow_str.lower().strip()

        alias_map = {
            "default": cls.GENERAL,
            "mistral": cls.GENERAL,
            "gemini": cls.GENERAL,
            "general": cls.GENERAL,
            "tables": cls.TABLES,
            "table": cls.TABLES,
            "azure_di": cls.TABLES,
            "azure-di": cls.TABLES,
            "azuredi": cls.TABLES,
            "azure": cls.TABLES,
            "forms": cls.TABLES,
            "text": cls.TEXT,
            "text_extraction": cls.TEXT,
            "pdfplumber": cls.TEXT,
            "ocr": cls.GENERAL,
        }

        if workflow_str in alias_map:
            return alias_map[workflow_str]

        for workflow_type in cls:
            if workflow_type.value == workflow_str:
                return workflow_type

        raise ValueError(
            f"Unknown workflow type: {workflow_str}. "
            f"Valid options: {[wf.value for wf in cls]}"
        )

    def __str__(self) -> str:
        """Return string representation."""
        return self.value
