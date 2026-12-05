"""
Test Suite for Orchestrator

Tests end-to-end workflow coordination against the typed PipelineResult API.
"""

import pytest

from core.orchestrator import Orchestrator
from core.schemas import (
    ExecutionStatus,
    Observation,
    Plan,
    Content,
    PipelineResult,
    PublishResult,
    RenderResult,
)


def _quote_data(platform: str = "youtube", **overrides) -> dict:
    data = {
        "platform": platform,
        "topic": "motivation",
        "quote": {"text": "Test quote", "author": "Test Author"},
        "posting_history": [],
    }
    data.update(overrides)
    return data


@pytest.fixture
def orch(tmp_path, monkeypatch):
    """Orchestrator running in an empty directory (no bg videos, no credentials)."""
    monkeypatch.chdir(tmp_path)
    for var in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return Orchestrator()


class TestOrchestrator:
    """Test suite for Orchestrator"""

    def test_orchestrator_initialization(self, orch):
        """Test orchestrator initializes all agents"""
        assert orch.planner is not None
        assert orch.creator is not None
        assert orch.renderer is not None
        assert orch.publisher is not None
        assert orch.observer is not None

    def test_dry_run_workflow(self, orch):
        """Dry-run completes every stage and simulates the publish"""
        result = orch.run(initial_data=_quote_data(), approval_required=False, dry_run=True)

        assert isinstance(result, PipelineResult)
        assert result.status == ExecutionStatus.SIMULATED
        assert result.dry_run is True
        assert result.failed_stage is None
        assert isinstance(result.plan, Plan)
        assert isinstance(result.content, Content)
        assert result.content.video_path is None
        assert result.render_result is None
        assert isinstance(result.publish_result, PublishResult)
        assert result.publish_result.status == ExecutionStatus.SIMULATED
        assert isinstance(result.observation, Observation)

        as_dict = result.to_dict()
        assert as_dict["status"] == "simulated"
        assert as_dict["run_id"] == result.run_id

    def test_custom_run_id_is_used(self, orch):
        """A caller-supplied run_id flows through to the result"""
        result = orch.run(
            initial_data=_quote_data(), approval_required=False, dry_run=True, run_id="custom-42"
        )
        assert result.run_id == "custom-42"
        assert result.publish_result.run_id == "custom-42"

    def test_render_failure_is_reported(self, orch):
        """Real mode without background videos fails cleanly at the render stage"""
        result = orch.run(initial_data=_quote_data(), approval_required=False, dry_run=False)

        assert result.status == ExecutionStatus.FAILED
        assert result.failed_stage == "render"
        assert "background videos" in result.error
        assert result.publish_result is None

    def test_workflow_without_identity(self, orch, monkeypatch, tmp_path):
        """With a rendered video but no credentials, publish reports NO_IDENTITY"""
        video = tmp_path / "out.mp4"
        video.write_bytes(b"\x00")

        monkeypatch.setattr(
            orch.renderer,
            "act",
            lambda ctx: RenderResult(
                video_path=str(video), duration=5.0, resolution=(1080, 1920), file_size_mb=0.1
            ),
        )
        monkeypatch.setattr(orch.publisher.executor_factory, "check_identity", lambda platform: False)

        result = orch.run(initial_data=_quote_data(), approval_required=False, dry_run=False)

        assert result.render_result is not None
        assert result.content.video_path == str(video)
        assert result.status == ExecutionStatus.NO_IDENTITY
        assert result.publish_result.status == ExecutionStatus.NO_IDENTITY
        assert result.publish_result.error_type == "missing_credentials"

    def test_planner_rejection(self, orch):
        """Workflow aborts before content creation when the daily limit is reached"""
        result = orch.run(
            initial_data=_quote_data(posting_history=["a", "b"], daily_limit=2),
            approval_required=False,
            dry_run=True,
        )

        assert result.status == ExecutionStatus.ABORTED
        assert result.plan is not None
        assert result.plan.should_post is False
        assert result.plan.reason == "Daily limit reached"
        assert result.content is None
        assert result.publish_result is None

    def test_approval_rejection_stops_pipeline(self, orch, monkeypatch):
        """A rejected plan approval stops the run with REJECTED"""
        monkeypatch.setattr("core.orchestrator.require_approval", lambda **kwargs: False)

        result = orch.run(initial_data=_quote_data(), approval_required=True, dry_run=True)

        assert result.status == ExecutionStatus.REJECTED
        assert result.failed_stage == "plan"
        assert result.content is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
