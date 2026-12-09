import uuid

from django.db import models


class SummaryUse(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey('project_management.Project', on_delete=models.PROTECT)
    grant = models.ForeignKey('project_management.ProjectInputGrant', on_delete=models.PROTECT)
    profile_revision = models.CharField(max_length=160)
    profile_definition_sha256 = models.CharField(max_length=64)
    model_provider = models.CharField(max_length=160)
    model_name = models.CharField(max_length=160)
    revision = models.PositiveIntegerField()
    state = models.CharField(max_length=16)
    payload = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['grant', 'profile_revision', 'profile_definition_sha256',
                        'model_provider', 'model_name'], name='pm_summary_use_scope',
            ),
        ]


class SummaryUseRevision(models.Model):
    project = models.ForeignKey('project_management.Project', on_delete=models.PROTECT)
    use = models.ForeignKey(SummaryUse, on_delete=models.PROTECT, related_name='history')
    revision = models.PositiveIntegerField()
    request_id = models.CharField(max_length=160)
    command_hash = models.CharField(max_length=64)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['project', 'request_id'], name='pm_summary_use_command'),
            models.UniqueConstraint(fields=['use', 'revision'], name='pm_summary_use_revision'),
        ]
        ordering = ['revision']
