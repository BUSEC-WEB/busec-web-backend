import factory

from .models import Member


class MemberFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Member

    name = factory.Sequence(lambda n: f"Committee Member {n}")
    position = "Secretary"
    tenure_year = 2025
    display_order = 0
    bio = ""
