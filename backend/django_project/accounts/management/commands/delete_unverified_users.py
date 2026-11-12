from datetime import timedelta
import logging

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = "Delete unverified users 24 hours after registration"

    def handle(self, *args, **options):
        User = get_user_model()
        cutoff = timezone.now() - timedelta(hours=24)
        deleted, _ = User.objects.filter(
            is_verified=False,
            created_at__lt=cutoff,
        ).delete()
        self.stdout.write(f"Deleted {deleted} records")
        logger.info("Deleted %s records" % deleted)