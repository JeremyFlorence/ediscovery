from django.urls import path

from . import views

app_name = "search"

urlpatterns = [
    path("", views.MatterSearchView.as_view(), name="matter_search"),
    path("save/", views.SaveSearchView.as_view(), name="save"),
    path("saved/<int:pk>/run/", views.RunSavedSearchView.as_view(), name="run_saved"),
    path("saved/<int:pk>/delete/", views.DeleteSavedSearchView.as_view(), name="delete_saved"),
]
