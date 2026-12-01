from typing import Union

from sd_metrics_lib.utils.time import TimeUnit, TimePolicy, Duration

from tasks.app.api.model import Task
from ..data.task_data import TaskData


class TaskDataExtractor:

    @staticmethod
    def extract_priority(task: Union[TaskData, 'Task']) -> int:
        if not task.priority:
            return 999
        return task.priority

    @staticmethod
    def extract_story_points(task: Union[TaskData, 'Task']) -> float:
        if not task.story_points:
            return 9999.0
        return task.story_points

    @staticmethod
    def extract_health_status_value(task: Union[TaskData, 'Task']) -> int:
        if not task.forecast or not task.forecast.health_status:
            return 0
        value = task.forecast.health_status.value
        return value if isinstance(value, int) else 0

    @staticmethod
    def extract_assignee_name(task: Union[TaskData, 'Task']) -> str:
        if not task.assignment or not task.assignment.assignee:
            return ""
        return task.assignment.assignee.display_name

    @staticmethod
    def extract_spent_time_seconds(task: Union[TaskData, 'Task']) -> float:
        if not task.time_tracking:
            return 0.0

        if hasattr(task.time_tracking, 'total_spent_time_days'):
            total_spent_time_days = task.time_tracking.total_spent_time_days
            if not total_spent_time_days:
                return 0.0
            return Duration.of(total_spent_time_days, TimeUnit.DAY).convert(TimeUnit.SECOND,
                                                                            TimePolicy.BUSINESS_HOURS).time_delta
        elif hasattr(task.time_tracking, 'total_spent_time'):
            total_spent_time = task.time_tracking.total_spent_time
            if not total_spent_time:
                return 0.0
            return total_spent_time.convert(TimeUnit.SECOND, TimePolicy.BUSINESS_HOURS).time_delta

        return 0.0
