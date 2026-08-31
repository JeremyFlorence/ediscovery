from django.urls import path

from . import views

app_name = "productions"

urlpatterns = [
    path("", views.ProductionListView.as_view(), name="list"),
    path("new/", views.ProductionCreateView.as_view(), name="create"),
    path("<int:pk>/", views.ProductionDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.ProductionUpdateView.as_view(), name="update"),
    path("<int:pk>/build/", views.ProductionBuildView.as_view(), name="build"),
    path("<int:pk>/lock/", views.ProductionLockView.as_view(), name="lock"),
    path("<int:pk>/produced/", views.ProductionProducedView.as_view(), name="produced"),
    path("<int:pk>/loadfile/", views.ProductionLoadFileView.as_view(), name="loadfile"),
]
