from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('project_management', '0008_summary_use')]

    operations = [
        migrations.RemoveConstraint('projectinputgrant', 'pm_input_grant_relation'),
        migrations.RemoveConstraint('projectinputgrantrevision', 'pm_input_grant_command'),
        migrations.AddField('projectinputgrant', 'kind',
                            models.CharField(default='linked_item', max_length=32)),
        migrations.AddField('projectinputgrantrevision', 'kind',
                            models.CharField(default='linked_item', max_length=32)),
        migrations.AddConstraint('projectinputgrant', models.UniqueConstraint(
            fields=['project', 'stage', 'kind', 'parent_stable_id', 'target_stable_id'],
            name='pm_input_grant_relation',
        )),
        migrations.AddConstraint('projectinputgrantrevision', models.UniqueConstraint(
            fields=['project', 'kind', 'request_id'], name='pm_input_grant_command',
        )),
    ]
