from .models import Notification


def unread_notifications(request):
    """Add unread notifications to every template context."""
    if request.user.is_authenticated:
        qs = Notification.objects.filter(user=request.user, is_read=False).order_by('-created_at')
        return {
            'unread_notifications': qs[:10],
            'unread_notification_count': qs.count(),
        }
    return {'unread_notifications': [], 'unread_notification_count': 0}
