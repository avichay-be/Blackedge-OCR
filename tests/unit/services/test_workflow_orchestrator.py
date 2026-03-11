"""
Unit tests for Workflow Orchestrator.

Tests the central orchestration of workflow execution.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.services.workflow_orchestrator import (
    WorkflowOrchestrator,
    get_workflow_orchestrator,
)
from src.workflows.workflow_types import WorkflowType
from src.models.workflow_models import WorkflowResult, ExtractedSection
from src.core.error_handling import ExtractionError


@pytest.mark.asyncio
class TestWorkflowOrchestrator:
    """Test cases for WorkflowOrchestrator."""

    def test_singleton_pattern(self):
        """Test that orchestrator follows singleton pattern."""
        orchestrator1 = WorkflowOrchestrator()
        orchestrator2 = WorkflowOrchestrator()

        assert orchestrator1 is orchestrator2

    def test_get_orchestrator_singleton(self):
        """Test that get_workflow_orchestrator returns singleton."""
        orchestrator1 = get_workflow_orchestrator()
        orchestrator2 = get_workflow_orchestrator()

        assert orchestrator1 is orchestrator2
        assert isinstance(orchestrator1, WorkflowOrchestrator)

    def test_initialization_creates_handlers(self):
        """Test that initialization creates all handlers."""
        orchestrator = WorkflowOrchestrator()

        assert len(orchestrator.workflow_handlers) == 3
        assert WorkflowType.GENERAL in orchestrator.workflow_handlers
        assert WorkflowType.TABLES in orchestrator.workflow_handlers
        assert WorkflowType.TEXT in orchestrator.workflow_handlers

    def test_get_handler_success(self):
        """Test getting a specific handler."""
        orchestrator = WorkflowOrchestrator()

        handler = orchestrator.get_handler(WorkflowType.GENERAL)
        assert handler is not None
        assert handler.workflow_type == WorkflowType.GENERAL

    def test_get_handler_invalid(self):
        """Test getting handler with invalid workflow type."""
        orchestrator = WorkflowOrchestrator()

        with pytest.raises(ValueError, match="Unknown workflow type"):
            orchestrator.get_handler("invalid")  # type: ignore

    def test_list_workflows(self):
        """Test listing all available workflows."""
        orchestrator = WorkflowOrchestrator()

        workflows = orchestrator.list_workflows()

        assert len(workflows) == 3
        assert "general" in workflows
        assert "tables" in workflows
        assert "text" in workflows

    @patch("src.services.workflow_orchestrator.get_workflow_type")
    async def test_execute_workflow_with_routing(self, mock_get_workflow_type):
        """Test workflow execution with automatic routing."""
        mock_get_workflow_type.return_value = WorkflowType.GENERAL

        orchestrator = WorkflowOrchestrator()

        mock_result = WorkflowResult(
            content="Test content",
            metadata={"workflow": "general", "pages": 1},
        )
        orchestrator.workflow_handlers[WorkflowType.GENERAL].execute = AsyncMock(
            return_value=mock_result
        )

        result = await orchestrator.execute_workflow(
            pdf_path="/test/path.pdf", query="extract data"
        )

        assert result.content == "Test content"
        assert result.metadata["workflow"] == "general"
        mock_get_workflow_type.assert_called_once_with("extract data", None)

    @patch("src.services.workflow_orchestrator.get_workflow_type")
    async def test_execute_workflow_with_explicit_workflow(
        self, mock_get_workflow_type
    ):
        """Test workflow execution with explicit workflow type."""
        mock_get_workflow_type.return_value = WorkflowType.TABLES

        orchestrator = WorkflowOrchestrator()

        mock_result = WorkflowResult(
            content="Tables content", metadata={"workflow": "tables", "pages": 2}
        )
        orchestrator.workflow_handlers[WorkflowType.TABLES].execute = AsyncMock(
            return_value=mock_result
        )

        result = await orchestrator.execute_workflow(
            pdf_path="/test/path.pdf", query="extract", explicit_workflow="tables"
        )

        assert result.content == "Tables content"
        assert result.metadata["workflow"] == "tables"
        mock_get_workflow_type.assert_called_once_with("extract", "tables")

    @patch("src.services.workflow_orchestrator.get_workflow_type")
    async def test_execute_workflow_with_validation(self, mock_get_workflow_type):
        """Test workflow execution with validation enabled."""
        mock_get_workflow_type.return_value = WorkflowType.GENERAL

        orchestrator = WorkflowOrchestrator()

        mock_result = WorkflowResult(
            content="Content",
            metadata={"workflow": "general"},
            validation_report={"similarity": 0.98},
        )
        orchestrator.workflow_handlers[WorkflowType.GENERAL].execute = AsyncMock(
            return_value=mock_result
        )

        result = await orchestrator.execute_workflow(
            pdf_path="/test/path.pdf", query="extract", enable_validation=True
        )

        assert result.content == "Content"

        orchestrator.workflow_handlers[WorkflowType.GENERAL].execute.assert_called_once()
        call_kwargs = orchestrator.workflow_handlers[
            WorkflowType.GENERAL
        ].execute.call_args[1]
        assert call_kwargs["enable_validation"] is True

    @patch("src.services.workflow_orchestrator.get_workflow_type")
    async def test_execute_workflow_handler_error(self, mock_get_workflow_type):
        """Test that handler errors are properly wrapped."""
        mock_get_workflow_type.return_value = WorkflowType.GENERAL

        orchestrator = WorkflowOrchestrator()

        orchestrator.workflow_handlers[WorkflowType.GENERAL].execute = AsyncMock(
            side_effect=Exception("Handler failed")
        )

        with pytest.raises(ExtractionError, match="Failed to execute"):
            await orchestrator.execute_workflow(
                pdf_path="/test/path.pdf", query="extract"
            )

    @patch("src.services.workflow_orchestrator.get_workflow_type")
    async def test_execute_workflow_all_types(self, mock_get_workflow_type):
        """Test execution with all workflow types."""
        orchestrator = WorkflowOrchestrator()

        for workflow_type in WorkflowType:
            mock_get_workflow_type.return_value = workflow_type

            mock_result = WorkflowResult(
                content=f"Content from {workflow_type.value}",
                metadata={"workflow": workflow_type.value},
            )
            orchestrator.workflow_handlers[workflow_type].execute = AsyncMock(
                return_value=mock_result
            )

            result = await orchestrator.execute_workflow(
                pdf_path="/test/path.pdf", query="test query"
            )

            assert result.content == f"Content from {workflow_type.value}"
            assert result.metadata["workflow"] == workflow_type.value
