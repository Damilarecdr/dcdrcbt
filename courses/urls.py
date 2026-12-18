from django.urls import path
from . import views
urlpatterns = [
    path("", views.home, name="course_list"),
    path("coordinator/dashboard/", views.coordinator_dashboard, name="coordinator_dashboard"),
    path("coordinator/create/", views.course_create, name="course_create"),
    path("coordinator/<int:pk>/edit/", views.course_edit, name="course_edit"),
    path("<slug:slug>/quizzes", views.course_detail, name="course_detail"),
]
