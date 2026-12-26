from typing import IO, Any

from django.core.files.base import ContentFile

from shared.image_resizer import resize_image

from .models import Member


def prepare_photo(photo: IO[bytes] | None) -> IO[bytes] | None:
    if not photo:
        return photo
    resized_bytes = resize_image(photo)
    return ContentFile(resized_bytes, name=photo.name)


def create_member(*, validated_data: dict[str, Any]) -> Member:
    photo = validated_data.pop("photo", None)
    if photo is not None:
        validated_data["photo"] = prepare_photo(photo)
    return Member.objects.create(**validated_data)


def update_member(*, member: Member, validated_data: dict[str, Any]) -> Member:
    if "photo" in validated_data and validated_data["photo"] is not None:
        validated_data["photo"] = prepare_photo(validated_data["photo"])
    for attr, value in validated_data.items():
        setattr(member, attr, value)
    member.save()
    return member
