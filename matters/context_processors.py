from .models import Matter


def user_matters(request):
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {}
    return {
        "nav_matters": Matter.objects.accessible_to(request.user).exclude(
            status=Matter.Status.ARCHIVED
        )[:15]
    }
