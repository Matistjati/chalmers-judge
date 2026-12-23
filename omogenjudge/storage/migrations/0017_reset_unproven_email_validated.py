from django.db import migrations


def reset_email_validated(apps, schema_editor):
    """Password registration used to mark emails as validated without any proof.

    Accounts without a usable password were created through OAuth, where the provider had verified the email.
    """
    accounts = apps.get_model('storage', 'Account').objects
    accounts.exclude(password__startswith='!').update(email_validated=False)
    accounts.filter(password__startswith='!').update(email_validated=True)


class Migration(migrations.Migration):
    dependencies = [
        ('storage', '0016_contest_freeze_duration'),
    ]

    operations = [
        migrations.RunPython(reset_email_validated, migrations.RunPython.noop),
    ]
