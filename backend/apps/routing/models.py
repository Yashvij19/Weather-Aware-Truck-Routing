from __future__ import annotations

from uuid import uuid4

from django.db import models


class Analysis(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    request = models.JSONField()
    response = models.JSONField()

    class Meta:
        ordering = ["-created_at"]
