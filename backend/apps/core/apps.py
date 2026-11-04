from django.apps import AppConfig
from django.db.backends.signals import connection_created

def configure_sqlite(sender, connection, **kwargs):
    """
    Configures SQLite for enterprise concurrency:
    - WAL (Write-Ahead Logging) allows concurrent reads and writes without blocking.
    - busy_timeout=30000 ensures queries wait up to 30 seconds instead of immediately erroring.
    - synchronous=NORMAL provides high throughput with safety.
    """
    if connection.vendor == 'sqlite':
        try:
            cursor = connection.cursor()
            cursor.execute('PRAGMA journal_mode=WAL;')
            cursor.execute('PRAGMA busy_timeout=30000;')
            cursor.execute('PRAGMA synchronous=NORMAL;')
        except Exception:
            pass

class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.core'

    def ready(self):
        connection_created.connect(configure_sqlite)

