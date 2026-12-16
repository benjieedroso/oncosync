from django.db import models
from django.contrib.auth.models import User
import uuid


class Case(models.Model):
    CASE_TYPE_CHOICES = [
        ('breast', 'Breast'),
        ('thyroid', 'Thyroid'),
    ]

    mrn = models.CharField('MRN', max_length=50)
    patient_name = models.CharField(max_length=200)
    case_type = models.CharField(max_length=20, choices=CASE_TYPE_CHOICES, blank=True)
    clinical_notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='cases')
    share_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.mrn} - {self.patient_name} ({self.get_case_type_display() or 'Unspecified'})"

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('case_detail', kwargs={'pk': self.pk})

    @property
    def case_type_label(self):
        return self.get_case_type_display() or 'Not selected'


class Plan(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='plans')
    label = models.CharField(max_length=50, blank=True)
    title = models.CharField(max_length=200, blank=True)
    details = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        name = self.label or f"Plan {self.order + 1}"
        return f"{name}: {self.title}" if self.title else name


class Marker(models.Model):
    IMAGE_CHOICES = [
        ('breast_front', 'Breast - Front View'),
        ('breast_left', 'Breast - Left View'),
        ('breast_right', 'Breast - Right View'),
        ('thyroid_1', 'Thyroid - View 1'),
        ('thyroid_2', 'Thyroid - View 2'),
    ]

    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='markers')
    image_key = models.CharField(max_length=50, choices=IMAGE_CHOICES)
    x_percent = models.FloatField(help_text='Horizontal position as percentage (0-100)')
    y_percent = models.FloatField(help_text='Vertical position as percentage (0-100)')
    name = models.CharField(max_length=200)
    size = models.CharField(max_length=100, blank=True)
    details = models.TextField(blank=True)
    grade = models.CharField('Class / Grade', max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.name} ({self.image_key})"


class Notification(models.Model):
    LEVEL_CHOICES = [
        ('info', 'Info'),
        ('success', 'Success'),
        ('warning', 'Warning'),
        ('danger', 'Danger'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES, default='info')
    is_read = models.BooleanField(default=False)
    link = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username}: {self.message[:40]}"


def create_notification(user, message, level='info', link=''):
    """Create a persisted notification for a user (replaces flash-message alerts)."""
    return Notification.objects.create(user=user, message=message, level=level, link=link)
