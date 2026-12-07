import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('project_management', '0004_report_meeting_changes')]

    operations = [
        migrations.CreateModel(
            name='ProjectFrozenList',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('approval_json', models.JSONField()),
                ('approval_hash', models.CharField(max_length=64)),
                ('population_hash', models.CharField(max_length=64)),
                ('workbook_bytes', models.BinaryField(null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('project', models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT, related_name='frozen_lists',
                    to='project_management.project')),
                ('stage', models.OneToOneField(
                    on_delete=django.db.models.deletion.PROTECT, related_name='frozen_list',
                    to='project_management.projectstage')),
            ],
        ),
    ]
