import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('project_management', '0007_project_history_import')]

    operations = [
        migrations.CreateModel(
            name='SummaryUse',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('profile_revision', models.CharField(max_length=160)),
                ('profile_definition_sha256', models.CharField(max_length=64)),
                ('model_provider', models.CharField(max_length=160)),
                ('model_name', models.CharField(max_length=160)),
                ('revision', models.PositiveIntegerField()),
                ('state', models.CharField(max_length=16)),
                ('payload', models.JSONField()),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                              to='project_management.project')),
                ('grant', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                            to='project_management.projectinputgrant')),
            ],
            options={'constraints': [
                models.UniqueConstraint(
                    fields=('grant', 'profile_revision', 'profile_definition_sha256',
                            'model_provider', 'model_name'), name='pm_summary_use_scope',
                ),
            ]},
        ),
        migrations.CreateModel(
            name='SummaryUseRevision',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('revision', models.PositiveIntegerField()),
                ('request_id', models.CharField(max_length=160)),
                ('command_hash', models.CharField(max_length=64)),
                ('payload', models.JSONField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                              to='project_management.project')),
                ('use', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                          related_name='history', to='project_management.summaryuse')),
            ],
            options={'ordering': ['revision'], 'constraints': [
                models.UniqueConstraint(fields=('project', 'request_id'), name='pm_summary_use_command'),
                models.UniqueConstraint(fields=('use', 'revision'), name='pm_summary_use_revision'),
            ]},
        ),
    ]
