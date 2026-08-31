from django.urls import path

from . import views

app_name = "documents_matter"

urlpatterns = [
    path("upload/", views.UploadView.as_view(), name="upload"),
    path("uploads/", views.UploadHistoryView.as_view(), name="upload_history"),
]
