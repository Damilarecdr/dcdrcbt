from django.urls import path
from . import views
urlpatterns = [
    path(
    "coordinator/quizzes/create/<int:course_id>/",
    views.quiz_create,
    name="quiz_create"
),

    path("coordinator/quizzes/<int:pk>/", views.quiz_manage, name="quiz_manage"),
    path("coordinator/quizzes/<int:pk>/edit/", views.quiz_edit, name="quiz_edit"),
    path("coordinator/quizzes/<int:pk>/upload-docx/", views.docx_upload, name="docx_upload"),
    path("coordinator/quizzes/<int:pk>/preview-docx/", views.docx_preview, name="docx_preview"),
    path(
    "quiz/<str:code>/<slug:slug>/",
    views.quiz_detail,
    name="quiz_detail"
),
    path(
    'quiz/<int:quiz_id>/questions/add/',
    views.question_create,
    name='question_create'
),

path(
    "coordinator/quizzes/<int:quiz_id>/questions/",
    views.question_list,
    name="question_list"
),

path(
    "coordinator/quizzes/<int:quiz_id>/questions/<int:question_id>/edit/",
    views.question_edit,
    name="question_edit"
),

path(
    "coordinator/quizzes/<int:quiz_id>/questions/<int:question_id>/delete/",
    views.question_delete,
    name="question_delete"
),
]
