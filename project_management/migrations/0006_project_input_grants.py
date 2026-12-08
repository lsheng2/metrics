import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('project_management', '0005_project_frozen_list')]

    operations = [
        migrations.CreateModel(
            name='ProjectInputGrant',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('parent_stable_id', models.CharField(max_length=64)),
                ('target_stable_id', models.CharField(max_length=64)),
                ('revision', models.PositiveIntegerField()),
                ('state', models.CharField(max_length=16)),
                ('payload', models.JSONField()),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                              to='project_management.project')),
                ('stage', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                            to='project_management.projectstage')),
            ],
            options={'constraints': [
                models.UniqueConstraint(
                    fields=('project', 'stage', 'parent_stable_id', 'target_stable_id'),
                    name='pm_input_grant_relation',
                ),
            ]},
        ),
        migrations.CreateModel(
            name='ProjectInputGrantRevision',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('revision', models.PositiveIntegerField()),
                ('request_id', models.CharField(max_length=160)),
                ('command_hash', models.CharField(max_length=64)),
                ('payload', models.JSONField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                              to='project_management.project')),
                ('grant', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                            related_name='history', to='project_management.projectinputgrant')),
            ],
            options={'ordering': ['revision'], 'constraints': [
                models.UniqueConstraint(fields=('project', 'request_id'), name='pm_input_grant_command'),
                models.UniqueConstraint(fields=('grant', 'revision'), name='pm_input_grant_revision'),
            ]},
        ),
    ]
