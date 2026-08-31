from django.urls import path

from . import views

app_name = "holds_public"

urlpatterns = [
    path("acknowledge/<uuid:token>/", views.AcknowledgeView.as_view(), name="acknowledge"),
]
