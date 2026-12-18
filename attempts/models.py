
import uuid

from django.db import models

from examinations.models import Quiz, Question, Option


class Student(models.Model):
    full_name = models.CharField(max_length=160)

    department = models.CharField(max_length=160)

    whatsapp_number = models.CharField(max_length=30)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.full_name


class Attempt(models.Model):
    token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    student = models.ForeignKey(
        Student,
        on_delete=models.PROTECT,
        related_name="attempts"
    )

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.PROTECT,
        related_name="attempts"
    )

    started_at = models.DateTimeField()

    deadline = models.DateTimeField()

    submitted_at = models.DateTimeField(
        null=True,
        blank=True
    )

    score = models.PositiveIntegerField(default=0)

    is_submitted = models.BooleanField(default=False)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.student.full_name} - {self.quiz.title}"


class AttemptQuestion(models.Model):
    attempt = models.ForeignKey(
        Attempt,
        on_delete=models.CASCADE,
        related_name="attempt_questions"
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.PROTECT
    )

    position = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["position"]

        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="unique_attempt_question_selection"
            ),
            models.UniqueConstraint(
                fields=["attempt", "position"],
                name="unique_attempt_question_position"
            )
        ]

    def __str__(self):
        return (
            f"{self.attempt.student.full_name} "
            f"- Question {self.position}"
        )


class StudentAnswer(models.Model):
    attempt = models.ForeignKey(
        Attempt,
        on_delete=models.CASCADE,
        related_name="answers"
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE
    )

    selected_option = models.ForeignKey(
        Option,
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="unique_attempt_question"
            )
        ]

    def __str__(self):
        return (
            f"{self.attempt.student.full_name} "
            f"- {self.question.text[:40]}"
        )
