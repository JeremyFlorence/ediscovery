from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="matters:list", permanent=False)),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("audit/", include("audit.urls")),
    path("holds/", include("holds.public_urls")),
    path("matters/", include("matters.urls")),
    path("matters/<int:matter_pk>/documents/", include("documents.matter_urls")),
    path("matters/<int:matter_pk>/search/", include("search.urls")),
    path("matters/<int:matter_pk>/review/", include("review.urls")),
    path("matters/<int:matter_pk>/holds/", include("holds.urls")),
    path("matters/<int:matter_pk>/productions/", include("productions.urls")),
    path("documents/", include("documents.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

