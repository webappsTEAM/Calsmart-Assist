from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from apps.staff.models import StaffAssignment


class Command(BaseCommand):
    help = 'Creates or updates an individual staff user account with explicit role (admin, manager, sales).'

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True)
        parser.add_argument('--password', required=True)
        parser.add_argument('--role', default='admin', choices=['admin', 'manager', 'sales'])
        parser.add_argument('--email', default='')
        parser.add_argument('--full-name', default='')

    def handle(self, *args, **options):
        username = options['username'].strip()
        password = options['password']
        role = options['role']
        if len(password) < 8:
            raise CommandError('Password must be at least 8 characters long.')

        parts = options['full_name'].strip().split(' ', 1) if options['full_name'].strip() else [username, '']
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': options['email'].strip().lower(),
                'first_name': parts[0],
                'last_name': parts[1] if len(parts) > 1 else '',
                'is_staff': True,
                'is_superuser': role == 'admin',
            },
        )
        user.set_password(password)
        user.is_staff = True
        user.is_superuser = (role == 'admin')
        user.is_active = True
        if options['email'].strip():
            user.email = options['email'].strip().lower()
        user.save()

        StaffAssignment.objects.update_or_create(
            user=user,
            defaults={'role': role, 'is_active': True},
        )
        action = 'Created' if created else 'Updated'
        self.stdout.write(self.style.SUCCESS(f"{action} staff user '{username}' with role '{role}'."))
