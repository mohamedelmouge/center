"""Grants are written when a video appears or a student joins a subject."""
from django.db.models.signals import post_save
from django.dispatch import receiver

from student.models.enrollment import Enrollment

from . import services
from .models import Video


@receiver(post_save, sender=Video)
def _grant_new_video(sender, instance, created, **kwargs):
    if created:
        services.grant_for_video(instance)


@receiver(post_save, sender=Enrollment)
def _grant_subject_videos(sender, instance, created, **kwargs):
    if created and instance.student_id:
        services.grant_for_student(instance.student)
