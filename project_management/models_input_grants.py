import uuid

from django.db import models


class ProjectInputGrant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey('project_management.Project', on_delete=models.PROTECT)
    stage = models.ForeignKey('project_management.ProjectStage', on_delete=models.PROTECT)
    kind = models.CharField(max_length=32, default='linked_item')
    parent_stable_id = models.CharField(max_length=64)
    target_stable_id = models.CharField(max_length=64)
    revision = models.PositiveIntegerField()
    state = models.CharField(max_length=16)
    payload = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['project', 'stage', 'kind', 'parent_stable_id', 'target_stable_id'],
                name='pm_input_grant_relation',
            ),
        ]


class ProjectInputGrantRevision(models.Model):
    project = models.ForeignKey('project_management.Project', on_delete=models.PROTECT)
    grant = models.ForeignKey(ProjectInputGrant, on_delete=models.PROTECT, related_name='history')
    revision = models.PositiveIntegerField()
    request_id = models.CharField(max_length=160)
    kind = models.CharField(max_length=32, default='linked_item')
    command_hash = models.CharField(max_length=64)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['project', 'kind', 'request_id'], name='pm_input_grant_command'),
            models.UniqueConstraint(fields=['grant', 'revision'], name='pm_input_grant_revision'),
        ]
        ordering = ['revision']
