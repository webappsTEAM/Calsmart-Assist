from django.db import migrations, models


def seed(apps, schema_editor):
    apps.get_model('voice', 'VoiceQuota').objects.get_or_create(name='global')


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(name='VoiceQuota', fields=[
            ('name', models.CharField(max_length=32, primary_key=True, serialize=False)),
            ('counters', models.JSONField(default=dict)),
        ]),
        migrations.CreateModel(name='VoiceReservation', fields=[
            ('request_id', models.UUIDField(primary_key=True, serialize=False)),
            ('session_id', models.UUIDField()),
            ('kind', models.CharField(max_length=8)),
            ('units', models.PositiveIntegerField()),
            ('created_at', models.DateTimeField(auto_now_add=True)),
        ]),
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
