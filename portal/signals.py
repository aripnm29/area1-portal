from django.contrib.auth.models import Group, Permission
from django.db.models.signals import post_migrate
from django.dispatch import receiver

from .roles import ROLE_GROUPS


@receiver(post_migrate)
def configure_portal_roles(sender, **kwargs):
    if sender.name != "portal":
        return
    for group_name, model_names in ROLE_GROUPS.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        if model_names is None:
            continue
        permissions = Permission.objects.filter(content_type__app_label="portal", content_type__model__in=model_names)
        group.permissions.set(permissions)
