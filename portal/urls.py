from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("performance/", views.performance, name="performance"),
    path("news/", views.news_list, name="news_list"),
    path("news/<slug:slug>/", views.news_detail, name="news_detail"),
    path("birthday/", views.birthdays, name="birthdays"),
    path("employees/<int:employee_id>/photo/", views.employee_photo, name="employee_photo"),
    path("events/", views.event_list, name="event_list"),
    path("events/<slug:slug>/", views.event_detail, name="event_detail"),
    path("gallery/", views.gallery, name="gallery"),
    path("gallery/album/<slug:slug>/", views.gallery_detail, name="gallery_detail"),
    path("about/", views.about, name="about"),
    path("tv/", views.tv_mode, name="tv_mode"),
    path("admin/login/", views.admin_login, name="admin_login"),
    path("admin/logout/", LogoutView.as_view(), name="admin_logout"),
    path("admin/", views.admin_dashboard, name="admin_dashboard"),
    path("admin/manage/<slug:module>/", views.admin_module, name="admin_module"),
    path("admin/manage/<slug:module>/new/", views.admin_edit, name="admin_create"),
    path("admin/manage/<slug:module>/<int:object_id>/edit/", views.admin_edit, name="admin_edit"),
    path("admin/manage/employees/<int:employee_id>/photo/", views.admin_employee_photo, name="admin_employee_photo"),
    path("admin/performance/import/", views.import_performance, name="admin_import"),
    path("admin/audit/", views.admin_audit, name="admin_audit"),
]
