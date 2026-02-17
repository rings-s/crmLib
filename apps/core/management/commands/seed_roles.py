from django.core.management.base import BaseCommand

from apps.core.permissions import ensure_roles


class Command(BaseCommand):
    help = "Create default role groups"

    def handle(self, *args, **options):
        ensure_roles()
        self.stdout.write(self.style.SUCCESS("Role groups created/ensured."))
