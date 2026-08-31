from django.urls import path

from . import views

app_name = "review"

urlpatterns = [
    path("", views.ReviewDashboardView.as_view(), name="dashboard"),
    path("documents/<int:pk>/code/", views.DocumentReviewUpdateView.as_view(), name="code_document"),
    path("bulk/", views.BulkActionView.as_view(), name="bulk_action"),
    path("tags/", views.TagListView.as_view(), name="tag_list"),
    path("tags/new/", views.TagCreateView.as_view(), name="tag_create"),
    path("tags/<int:pk>/delete/", views.TagDeleteView.as_view(), name="tag_delete"),
    path("assignments/", views.AssignmentListView.as_view(), name="assignment_list"),
    path("assignments/new/", views.AssignmentCreateView.as_view(), name="assignment_create"),
    path("assignments/<int:pk>/", views.AssignmentDetailView.as_view(), name="assignment_detail"),
    path("assignments/<int:pk>/complete/", views.AssignmentCompleteView.as_view(), name="assignment_complete"),
]
