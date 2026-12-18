from django.urls import path
from . import views

urlpatterns = [
 
    # Start examination
    path(
        "quiz/<str:code>/<slug:slug>/start/",
        views.start_attempt,
        name="start_attempt"
    ),

    # Take examination
    path(
        "exam/<uuid:token>/",
        views.take_exam,
        name="take_exam"
    ),

    # Examination result
    path(
        "result/<uuid:token>/",
        views.exam_result,
        name="exam_result"
    ),




    # Coordinator result management
    path(
        "coordinator/quiz/<int:quiz_id>/results/",
        views.coordinator_quiz_results,
        name="coordinator_quiz_results"
    ),

    path(
        "coordinator/result/<uuid:token>/",
        views.coordinator_student_result,
        name="coordinator_student_result"
    ),

    path(
        "coordinator/result/<uuid:token>/download/",
        views.download_student_result,
        name="download_student_result"
    ),

    path(
        "coordinator/quiz/<int:quiz_id>/results/download/",
        views.download_quiz_results,
        name="download_quiz_results"
    ),
]
