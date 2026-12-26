from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.permissions import IsExecutive

from .models import Member
from .serializers import MemberSerializer
from .services import create_member, update_member

TenureYearsResponseSerializer = inline_serializer(
    name="MemberTenureYearsResponse",
    fields={"years": serializers.ListField(child=serializers.IntegerField())},
)


class MemberListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsExecutive()]

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="tenure_year",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Filter members by tenure start year.",
            )
        ],
        responses={200: MemberSerializer(many=True), 400: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        queryset = Member.objects.all()
        tenure_year = request.query_params.get("tenure_year")
        if tenure_year is not None:
            try:
                queryset = queryset.filter(tenure_year=int(tenure_year))
            except ValueError:
                return Response(
                    {"detail": "tenure_year must be an integer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        serializer = MemberSerializer(queryset, many=True, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        request=MemberSerializer,
        responses={201: MemberSerializer},
    )
    def post(self, request):
        serializer = MemberSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        member = create_member(validated_data=serializer.validated_data)
        output = MemberSerializer(member, context={"request": request})
        return Response(output.data, status=status.HTTP_201_CREATED)


class MemberDetailView(APIView):
    permission_classes = (IsExecutive,)

    def _get_object(self, pk: int) -> Member:
        return get_object_or_404(Member, pk=pk)

    @extend_schema(responses={200: MemberSerializer})
    def get(self, request, pk: int):
        member = self._get_object(pk)
        serializer = MemberSerializer(member, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(request=MemberSerializer, responses={200: MemberSerializer})
    def patch(self, request, pk: int):
        member = self._get_object(pk)
        serializer = MemberSerializer(
            member, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        updated = update_member(member=member, validated_data=serializer.validated_data)
        output = MemberSerializer(updated, context={"request": request})
        return Response(output.data, status=status.HTTP_200_OK)

    @extend_schema(request=MemberSerializer, responses={200: MemberSerializer})
    def put(self, request, pk: int):
        member = self._get_object(pk)
        serializer = MemberSerializer(
            member, data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        updated = update_member(member=member, validated_data=serializer.validated_data)
        output = MemberSerializer(updated, context={"request": request})
        return Response(output.data, status=status.HTTP_200_OK)

    @extend_schema(responses={204: None})
    def delete(self, request, pk: int):
        member = self._get_object(pk)
        member.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MemberTenureYearsView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(responses={200: TenureYearsResponseSerializer})
    def get(self, request):
        years = list(
            Member.objects.values_list("tenure_year", flat=True)
            .distinct()
            .order_by("-tenure_year")
        )
        return Response({"years": years}, status=status.HTTP_200_OK)
