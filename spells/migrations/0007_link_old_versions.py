from django.db import migrations


def link(apps, schema_editor):
    """Бұрынғы нұсқалар бір сызықпен өскен: әрқайсысы алдыңғысына жалғанады, хэші есептеледі."""
    from spells.git import seal_sha
    IdeaVersion = apps.get_model('spells', 'IdeaVersion')
    last = {}
    for v in IdeaVersion.objects.order_by('idea_id', 'version_number'):
        v.parent = last.get(v.idea_id)
        v.sha = seal_sha(v)
        v.save(update_fields=['parent', 'sha'])
        last[v.idea_id] = v


class Migration(migrations.Migration):
    dependencies = [('spells', '0006_git_branches')]
    operations = [migrations.RunPython(link, migrations.RunPython.noop)]
