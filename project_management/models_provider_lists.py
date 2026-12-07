import uuid

from django.db import models


class ProjectFrozenList(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey('project_management.Project', on_delete=models.PROTECT,
                                related_name='frozen_lists')
    stage = models.OneToOneField('project_management.ProjectStage', on_delete=models.PROTECT,
                                related_name='frozen_list')
    approval_json = models.JSONField()
    approval_hash = models.CharField(max_length=64)
    population_hash = models.CharField(max_length=64)
    workbook_bytes = models.BinaryField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
