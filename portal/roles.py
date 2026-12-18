ROLE_GROUPS = {
    "Super Admin": None,
    "Performance Admin": {"performanceindicator", "performancerecord", "importbatch"},
    "News Admin": {"newsitem"},
    "HR Admin": {"employeebirthday"},
    "Gallery/Event Admin": {"event", "galleryalbum", "gallerymedia"},
}


def can_manage(user, module):
    if not user.is_authenticated or not user.is_staff:
        return False
    if user.is_superuser or user.groups.filter(name="Super Admin").exists():
        return True
    group_by_module = {
        "news": "News Admin",
        "performance": "Performance Admin",
        "birthday": "HR Admin",
        "events": "Gallery/Event Admin",
        "gallery": "Gallery/Event Admin",
        "about": "Super Admin",
    }
    return user.groups.filter(name=group_by_module.get(module, "")).exists()
