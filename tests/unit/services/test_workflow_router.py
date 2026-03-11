"""
Unit tests for Workflow Router.

Tests the intelligent routing logic that selects workflows based on query keywords.
"""

import pytest

from src.services.workflow_router import (
    get_workflow_type,
    get_workflow_description,
    list_available_workflows,
)
from src.workflows.workflow_types import WorkflowType


class TestWorkflowRouter:
    """Test cases for workflow routing."""

    def test_explicit_workflow_overrides_query(self):
        """Test that explicit workflow overrides query-based routing."""
        result = get_workflow_type(query="extract tables", explicit_workflow="general")
        assert result == WorkflowType.GENERAL

        result = get_workflow_type(query="use azure di", explicit_workflow="text")
        assert result == WorkflowType.TEXT

    def test_explicit_workflow_invalid(self):
        """Test that invalid explicit workflow raises ValueError."""
        with pytest.raises(ValueError, match="Invalid workflow type"):
            get_workflow_type(query="test", explicit_workflow="invalid_workflow")

    def test_tables_routing(self):
        """Test routing to tables workflow."""
        queries = [
            "extract tables",
            "use azure di",
            "extract with document intelligence",
            "smart tables",
            "extract forms",
            "invoice extraction",
            "structured document",
            "preserve layout",
        ]

        for query in queries:
            result = get_workflow_type(query)
            assert result == WorkflowType.TABLES, f"Failed for query: {query}"

    def test_text_routing(self):
        """Test routing to text workflow."""
        queries = [
            "text extraction only",
            "text only please",
            "use pdfplumber",
            "no ai please",
            "raw text extraction",
            "simple extraction",
            "plain text",
        ]

        for query in queries:
            result = get_workflow_type(query)
            assert result == WorkflowType.TEXT, f"Failed for query: {query}"

    def test_general_default_routing(self):
        """Test that general is the default workflow."""
        queries = [
            "extract all content",
            "get the data",
            "process this pdf",
            "",
            "random query without keywords",
        ]

        for query in queries:
            result = get_workflow_type(query)
            assert result == WorkflowType.GENERAL, f"Failed for query: {query}"

    def test_routing_priority_tables_over_text(self):
        """Test that tables has higher priority than text."""
        result = get_workflow_type("tables with text extraction")
        assert result == WorkflowType.TABLES

    def test_routing_case_insensitive(self):
        """Test that routing is case insensitive."""
        assert get_workflow_type("TABLES extraction") == WorkflowType.TABLES
        assert get_workflow_type("Plain Text") == WorkflowType.TEXT

    def test_get_workflow_description(self):
        """Test workflow descriptions."""
        for workflow_type in WorkflowType:
            description = get_workflow_description(workflow_type)
            assert isinstance(description, str)
            assert len(description) > 0

    def test_list_available_workflows(self):
        """Test listing all workflows."""
        workflows = list_available_workflows()

        assert isinstance(workflows, dict)
        assert len(workflows) == 3
        assert "general" in workflows
        assert "tables" in workflows
        assert "text" in workflows

        for workflow_name, description in workflows.items():
            assert isinstance(description, str)
            assert len(description) > 0

    def test_empty_query(self):
        """Test that empty query defaults to general."""
        assert get_workflow_type("") == WorkflowType.GENERAL
        assert get_workflow_type("   ") == WorkflowType.GENERAL

    def test_none_query(self):
        """Test that None query defaults to general."""
        assert get_workflow_type(None) == WorkflowType.GENERAL
