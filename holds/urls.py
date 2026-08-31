from django.urls import path

from . import views

app_name = "holds"

urlpatterns = [
    path("", views.HoldListView.as_view(), name="list"),
    path("new/", views.HoldCreateView.as_view(), name="create"),
    path("<int:pk>/", views.HoldDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.HoldUpdateView.as_view(), name="update"),
    path("<int:pk>/custodians/add/", views.HoldAddCustodiansView.as_view(), name="add_custodians"),
    path("<int:pk>/activate/", views.HoldActivateView.as_view(), name="activate"),
    path("<int:pk>/release/", views.HoldReleaseView.as_view(), name="release"),
    path("<int:pk>/notices/<int:notice_pk>/remind/", views.NoticeRemindView.as_view(), name="remind"),
]
