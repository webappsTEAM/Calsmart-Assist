from django.core.management.base import BaseCommand
from apps.uploads.lifecycle import cleanup_expired_visitor_documents


class Command(BaseCommand):
    help = 'Cleans up expired temporary visitor uploaded documents and their derived artifacts.'

    def add_arguments(self, parser):
        parser.add_argument('--batch-size', type=int, default=50)

    def handle(self, *args, **options):
        stats = cleanup_expired_visitor_documents(batch_size=options['batch_size'])
        self.stdout.write(
            self.style.SUCCESS(
                f"Cleanup complete: claimed={stats['claimed']}, deleted={stats['deleted']}, failed={stats['failed']}"
            )
        )
