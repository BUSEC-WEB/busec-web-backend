from rest_framework import serializers

from .models import Member


class MemberSerializer(serializers.ModelSerializer[Member]):
    tenure_label = serializers.CharField(read_only=True)

    class Meta:
        model = Member
        fields = (
            "id",
            "name",
            "position",
            "photo",
            "tenure_year",
            "tenure_label",
            "display_order",
            "bio",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "tenure_label", "created_at", "updated_at")
