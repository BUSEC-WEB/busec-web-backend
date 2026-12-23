from django.urls import path

from .views import MemberDetailView, MemberListCreateView, MemberTenureYearsView

app_name = "committee"

urlpatterns = [
    path("members/", MemberListCreateView.as_view(), name="member-list-create"),
    path("members/years/", MemberTenureYearsView.as_view(), name="member-years"),
    path("members/<int:pk>/", MemberDetailView.as_view(), name="member-detail"),
]
