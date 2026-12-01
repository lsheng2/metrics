from collections import defaultdict
from typing import List, Dict, Union, Optional, Callable

from tasks.app.api.model import WorkflowConfig, SortingConfig
from ..data.hierarchical_item_data import HierarchicalItemData
from ..data.task_data import TaskData
from .task_sort_utils import TaskSortUtils


class TaskGroupingUtils:

    @staticmethod
    def group_ui_tasks_by_member_group_and_stage(
            ui_tasks: List[TaskData],
            workflow_config: WorkflowConfig,
            sorting_config: Optional[SortingConfig] = None
    ) -> Union[List[HierarchicalItemData], List[TaskData]]:
        if not ui_tasks:
            return []

        has_meaningful_member_groups = TaskGroupingUtils._has_meaningful_member_groups(ui_tasks)
        has_meaningful_stages = TaskGroupingUtils._has_meaningful_stages(ui_tasks)

        if not has_meaningful_member_groups and not has_meaningful_stages:
            return TaskSortUtils.sort_tasks(ui_tasks, sorting_config)

        if has_meaningful_member_groups and has_meaningful_stages:
            return TaskGroupingUtils._create_member_group_and_stage_groups(ui_tasks, workflow_config, sorting_config)

        if has_meaningful_stages:
            return TaskGroupingUtils._create_stage_groups_only(ui_tasks, workflow_config, sorting_config)

        if has_meaningful_member_groups:
            return TaskGroupingUtils._create_member_group_groups_only(ui_tasks, sorting_config)

        return TaskSortUtils.sort_tasks(ui_tasks, sorting_config)

    @staticmethod
    def group_tasks_by_all_stage_columns(
            ui_tasks: List[TaskData],
            workflow_config: WorkflowConfig,
            sorting_config: Optional[SortingConfig] = None
    ) -> List[HierarchicalItemData]:
        stages_dict = TaskGroupingUtils._group_ui_tasks_by_stage(ui_tasks)

        columns = []
        for stage_name in workflow_config.stages.keys():
            stage_tasks = TaskSortUtils.sort_tasks(stages_dict.get(stage_name, []), sorting_config)
            columns.append(HierarchicalItemData(
                name=stage_name,
                type="stage",
                count=len(stage_tasks),
                items=stage_tasks
            ))

        return columns

    @staticmethod
    def group_tasks_by_key(tasks: List[TaskData],
                            key_extractor: Callable[[TaskData], Optional[str]],
                            group_type: str) -> List[HierarchicalItemData]:
        groups = defaultdict(list)
        for task in tasks:
            key = key_extractor(task)
            if key is not None:
                groups[key].append(task)

        return [
            HierarchicalItemData(name=name, type=group_type, count=len(group_tasks), items=group_tasks)
            for name, group_tasks in sorted(groups.items())
        ]

    @staticmethod
    def _has_meaningful_member_groups(ui_tasks: List[TaskData]) -> bool:
        unique_groups = set()
        for task in ui_tasks:
            member_group = TaskGroupingUtils._extract_member_group_name(task)
            if member_group is not None:
                unique_groups.add(member_group)
        return len(unique_groups) > 1

    @staticmethod
    def _has_meaningful_stages(ui_tasks: List[TaskData]) -> bool:
        unique_stages = set()
        for task in ui_tasks:
            stage = TaskGroupingUtils._extract_stage_name(task)
            if stage is not None:
                unique_stages.add(stage)
        return len(unique_stages) >= 1

    @staticmethod
    def _create_member_group_and_stage_groups(
        ui_tasks: List[TaskData],
        workflow_config: WorkflowConfig,
        sorting_config: Optional[SortingConfig]
    ) -> List[HierarchicalItemData]:
        stage_order = list(workflow_config.stages.keys())
        member_groups = TaskGroupingUtils._group_ui_tasks_by_member_group(ui_tasks)

        grouped_result = []

        for member_group_name in sorted(member_groups.keys()):
            if member_group_name is None:
                continue

            member_group_tasks = member_groups[member_group_name]
            stages_dict = TaskGroupingUtils._group_ui_tasks_by_stage(member_group_tasks)
            stage_groups = TaskGroupingUtils._create_stage_item_groups(stages_dict, stage_order, sorting_config)

            if stage_groups:
                grouped_result.append(HierarchicalItemData(
                    name=member_group_name,
                    type="member_group",
                    count=len(member_group_tasks),
                    items=stage_groups
                ))

        return grouped_result

    @staticmethod
    def _create_stage_groups_only(
        ui_tasks: List[TaskData],
        workflow_config: WorkflowConfig,
        sorting_config: Optional[SortingConfig]
    ) -> List[HierarchicalItemData]:
        stage_order = list(workflow_config.stages.keys())
        stages_dict = TaskGroupingUtils._group_ui_tasks_by_stage(ui_tasks)
        return TaskGroupingUtils._create_stage_item_groups(stages_dict, stage_order, sorting_config)

    @staticmethod
    def _create_member_group_groups_only(
        ui_tasks: List[TaskData],
        sorting_config: Optional[SortingConfig]
    ) -> List[HierarchicalItemData]:
        member_groups = TaskGroupingUtils._group_ui_tasks_by_member_group(ui_tasks)

        grouped_result = []

        for member_group_name in sorted(member_groups.keys()):
            if member_group_name is None:
                continue

            member_group_tasks = member_groups[member_group_name]
            sorted_tasks = TaskSortUtils.sort_tasks(member_group_tasks, sorting_config)

            grouped_result.append(HierarchicalItemData(
                name=member_group_name,
                type="member_group",
                count=len(sorted_tasks),
                items=sorted_tasks
            ))

        return grouped_result

    @staticmethod
    def _group_ui_tasks_by_member_group(ui_tasks: List[TaskData]) -> Dict[Optional[str], List[TaskData]]:
        member_groups = defaultdict(list)
        for task in ui_tasks:
            member_groups[TaskGroupingUtils._extract_member_group_name(task)].append(task)
        return member_groups

    @staticmethod
    def _group_ui_tasks_by_stage(ui_tasks: List[TaskData]) -> Dict[Optional[str], List[TaskData]]:
        stages_dict = defaultdict(list)
        for task in ui_tasks:
            stages_dict[TaskGroupingUtils._extract_stage_name(task)].append(task)
        return stages_dict

    @staticmethod
    def _create_stage_item_groups(
        stages_dict: Dict[Optional[str], List[TaskData]],
        stage_order: List[str],
        sorting_config: Optional[SortingConfig]
    ) -> List[HierarchicalItemData]:
        stage_groups = []
        valid_stages = {k: v for k, v in stages_dict.items() if k is not None}

        sorted_stage_names = sorted(
            valid_stages.keys(),
            key=lambda stage_name: TaskGroupingUtils._calculate_stage_sort_key(stage_name, stage_order)
        )

        for stage_name in sorted_stage_names:
            stage_tasks = valid_stages[stage_name]
            sorted_tasks = TaskSortUtils.sort_tasks(stage_tasks, sorting_config)

            stage_groups.append(HierarchicalItemData(
                name=stage_name,
                type="stage",
                count=len(sorted_tasks),
                items=sorted_tasks
            ))

        return stage_groups

    @staticmethod
    def _extract_member_group_name(ui_task: TaskData) -> Optional[str]:
        if ui_task.assignment and ui_task.assignment.member_group:
            return ui_task.assignment.member_group.name
        return None

    @staticmethod
    def _extract_stage_name(ui_task: TaskData) -> Optional[str]:
        return ui_task.stage

    @staticmethod
    def _calculate_stage_sort_key(stage_name: str, stage_order: List[str]) -> tuple[int, str]:
        return (stage_order.index(stage_name) if stage_name in stage_order else len(stage_order), stage_name)
