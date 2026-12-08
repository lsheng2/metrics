from django.db import models


class ProjectHistoryImportPlan(models.Model):
    id = models.CharField(max_length=64, primary_key=True)
    project = models.ForeignKey('project_management.Project', on_delete=models.PROTECT)
    stage = models.ForeignKey('project_management.ProjectStage', on_delete=models.PROTECT)
    owner_subject = models.CharField(max_length=160)
    payload = models.JSONField()
    binding = models.JSONField()


class ProjectHistoryImportCommand(models.Model):
    project = models.ForeignKey('project_management.Project', on_delete=models.PROTECT)
    stage = models.ForeignKey('project_management.ProjectStage', on_delete=models.PROTECT)
    owner_subject = models.CharField(max_length=160)
    request_id = models.CharField(max_length=160)
    command_hash = models.CharField(max_length=64)
    plan = models.ForeignKey(ProjectHistoryImportPlan, on_delete=models.PROTECT)
    import_id = models.CharField(max_length=64)
    accepted_at = models.DateTimeField()
    deadline_at = models.DateTimeField()
    commit_id = models.CharField(max_length=40, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['project', 'stage', 'owner_subject', 'request_id'],
                                    name='pm_history_import_command'),
        ]
