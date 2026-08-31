from django.urls import path

from . import views

app_name = "matters"

urlpatterns = [
    path("", views.MatterListView.as_view(), name="list"),
    path("new/", views.MatterCreateView.as_view(), name="create"),
    path("<int:pk>/", views.MatterDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.MatterUpdateView.as_view(), name="update"),
    path("<int:matter_pk>/members/add/", views.MembershipCreateView.as_view(), name="member_add"),
    path("<int:matter_pk>/members/<int:pk>/remove/", views.MembershipDeleteView.as_view(), name="member_remove"),
    path("<int:matter_pk>/custodians/", views.CustodianListView.as_view(), name="custodian_list"),
    path("<int:matter_pk>/custodians/new/", views.CustodianCreateView.as_view(), name="custodian_create"),
    path("<int:matter_pk>/custodians/<int:pk>/", views.CustodianDetailView.as_view(), name="custodian_detail"),
    path("<int:matter_pk>/custodians/<int:pk>/edit/", views.CustodianUpdateView.as_view(), name="custodian_update"),
]
