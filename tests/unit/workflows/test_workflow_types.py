"""
Unit tests for Workflow Types.

Tests the workflow enumeration and type conversion.
"""

import pytest

from src.workflows.workflow_types import WorkflowType


class TestWorkflowType:
    """Test cases for WorkflowType enum."""

    def test_enum_values(self):
        """Test that all expected workflow types exist."""
        assert WorkflowType.GENERAL.value == "general"
        assert WorkflowType.TABLES.value == "tables"
        assert WorkflowType.TEXT.value == "text"

    def test_from_string_exact_match(self):
        """Test conversion from exact string match."""
        assert WorkflowType.from_string("general") == WorkflowType.GENERAL
        assert WorkflowType.from_string("tables") == WorkflowType.TABLES
        assert WorkflowType.from_string("text") == WorkflowType.TEXT

    def test_from_string_case_insensitive(self):
        """Test that string conversion is case insensitive."""
        assert WorkflowType.from_string("GENERAL") == WorkflowType.GENERAL
        assert WorkflowType.from_string("General") == WorkflowType.GENERAL
        assert WorkflowType.from_string("TABLES") == WorkflowType.TABLES

    def test_from_string_with_whitespace(self):
        """Test that string conversion handles whitespace."""
        assert WorkflowType.from_string("  general  ") == WorkflowType.GENERAL
        assert WorkflowType.from_string("\ttables\n") == WorkflowType.TABLES

    def test_from_string_aliases(self):
        """Test that common aliases work."""
        assert WorkflowType.from_string("default") == WorkflowType.GENERAL
        assert WorkflowType.from_string("mistral") == WorkflowType.GENERAL
        assert WorkflowType.from_string("gemini") == WorkflowType.GENERAL
        assert WorkflowType.from_string("azure") == WorkflowType.TABLES
        assert WorkflowType.from_string("azure_di") == WorkflowType.TABLES
        assert WorkflowType.from_string("azure-di") == WorkflowType.TABLES
        assert WorkflowType.from_string("forms") == WorkflowType.TABLES
        assert WorkflowType.from_string("pdfplumber") == WorkflowType.TEXT
        assert WorkflowType.from_string("text_extraction") == WorkflowType.TEXT
        assert WorkflowType.from_string("ocr") == WorkflowType.GENERAL

    def test_from_string_invalid(self):
        """Test that invalid strings raise ValueError."""
        with pytest.raises(ValueError, match="Unknown workflow type"):
            WorkflowType.from_string("invalid_workflow")

        with pytest.raises(ValueError, match="Unknown workflow type"):
            WorkflowType.from_string("foobar")

    def test_str_representation(self):
        """Test string representation."""
        assert str(WorkflowType.GENERAL) == "general"
        assert str(WorkflowType.TABLES) == "tables"
        assert str(WorkflowType.TEXT) == "text"

    def test_all_workflow_types_count(self):
        """Test that we have exactly 3 workflow types."""
        all_types = list(WorkflowType)
        assert len(all_types) == 3
