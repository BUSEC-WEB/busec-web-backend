from django.db import models

from shared.storage import StorageAlias


# PRD requirements for this slice:
# - Member: name, position, photo, tenure year (§5.4)
# - Filter members by tenure year (§5.4)
# - Executives add/update members (§5.4)
class Member(models.Model):
    name = models.CharField(max_length=255)
    position = models.CharField(max_length=255)
    photo = models.ImageField(
        upload_to="committee/",
        storage=StorageAlias("public_media"),
        blank=True,
        null=True,
    )
    tenure_year = models.IntegerField()
    display_order = models.IntegerField(default=0)
    bio = models.TextField(max_length=500, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-tenure_year", "display_order", "name")

    @property
    def tenure_label(self) -> str:
        return f"{self.tenure_year}/{self.tenure_year + 1}"

    def __str__(self) -> str:
        return f"{self.name} ({self.tenure_label})"
