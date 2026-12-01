"""Configured task settings that other modules may read."""
from ..domain.model.config import SortingConfig, WorkflowConfig
from ...container import tasks_container


def get_workflow_config() -> WorkflowConfig:
    return tasks_container.get_workflow_config()


def get_sorting_config() -> SortingConfig:
    return tasks_container.get_sorting_config()


__all__ = ['get_sorting_config', 'get_workflow_config']
