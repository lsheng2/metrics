from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('project_management', '0006_project_input_grants')]

    operations = [
        migrations.CreateModel(
            name='ProjectHistoryImportPlan',
            fields=[
                ('id', models.CharField(max_length=64, primary_key=True, serialize=False)),
                ('owner_subject', models.CharField(max_length=160)),
                ('payload', models.JSONField()),
                ('binding', models.JSONField()),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                              to='project_management.project')),
                ('stage', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                            to='project_management.projectstage')),
            ],
        ),
        migrations.CreateModel(
            name='ProjectHistoryImportCommand',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('owner_subject', models.CharField(max_length=160)),
                ('request_id', models.CharField(max_length=160)),
                ('command_hash', models.CharField(max_length=64)),
                ('import_id', models.CharField(max_length=64)),
                ('accepted_at', models.DateTimeField()),
                ('deadline_at', models.DateTimeField()),
                ('commit_id', models.CharField(max_length=40, null=True)),
                ('plan', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                           to='project_management.projecthistoryimportplan')),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                              to='project_management.project')),
                ('stage', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                            to='project_management.projectstage')),
            ],
            options={'constraints': [
                models.UniqueConstraint(fields=('project', 'stage', 'owner_subject', 'request_id'),
                                        name='pm_history_import_command'),
            ]},
        ),
    ]
