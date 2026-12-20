from __future__ import annotations

from datetime import UTC, datetime, timedelta

from django.core.management.base import BaseCommand

from apps.routing.models import Analysis


class Command(BaseCommand):
    help = "Delete stored analyses older than 7 days."

    def handle(self, *args: object, **options: object) -> None:
        cutoff = datetime.now(UTC) - timedelta(days=7)
        deleted, _ = Analysis.objects.filter(created_at__lt=cutoff).delete()
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} expired analyses."))
