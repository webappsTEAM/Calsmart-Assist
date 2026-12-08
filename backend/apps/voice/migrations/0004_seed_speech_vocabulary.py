"""Initial, editable speech vocabulary. Administrators may change or disable any row.

Product names are NOT stored here as a list: the vocabulary reads the published catalog.
The product rows below only add reported mis-hearings, and do nothing unless a published
product carries that name.
"""
from django.db import migrations

ORDINARY_CALCIUM = ['food', 'foods', 'diet', 'vitamin', 'bone', 'bones', 'teeth', 'milk', 'tablet', 'tablets',
                    'supplement', 'supplements', 'deficiency', 'carbonate', 'chloride', 'nutrition',
                    'contains', 'rich', 'mg', 'blood', 'health']
MISHEARD = [
    ('CALDIM', 'company', ['calcium', 'call dim'], ORDINARY_CALCIUM),
    ('CALTIMS', 'product', ['call times'], ['hours', 'schedule', 'phone']),
    ('CALBUY', 'product', ['call by', 'call buy'], ['tomorrow', 'today', 'tonight', 'office', 'visit']),
    ('CalSteel', 'product', ['call steel'], []),
]
TERMS = ['product', 'timesheet', 'employee', 'attendance', 'payroll', 'procurement', 'inventory', 'warehouse',
         'purchase order', 'goods receipt', 'GRN', 'BOQ', 'BOM', 'RFQ', 'ERP', 'WMS', 'TMS',
         'structural steel', 'estimation', 'fabrication', 'geofencing', 'management']


def seed(apps, schema_editor):
    Term = apps.get_model('voice', 'SpeechVocabularyTerm')
    for canonical, kind, alternatives, cues in MISHEARD:
        Term.objects.get_or_create(canonical=canonical, language='any', defaults={
            'kind': kind, 'alternatives': alternatives, 'ordinary_cues': cues})
    for term in TERMS:
        Term.objects.get_or_create(canonical=term, language='any', defaults={'kind': 'term'})


class Migration(migrations.Migration):
    dependencies = [('voice', '0003_speechvocabularyterm')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
