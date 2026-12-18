from django.db import models
from django.utils import timezone
from courses.models import Course


from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from courses.models import Course



from django.db import models
from django.utils import timezone
from django.utils.text import slugify
import uuid

from courses.models import Course



import uuid

from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from django.core.validators import MinValueValidator

from courses.models import Course


class Quiz(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="quizzes"
    )

    code = models.CharField(
        max_length=30,
        unique=True,
        blank=True
    )

    title = models.CharField(max_length=180)

    slug = models.SlugField(
        max_length=220,
        unique=True,
        blank=True
    )

    instructions = models.TextField(blank=True)

    duration_minutes = models.PositiveIntegerField(default=30)

    # Coordinator sets the number of questions students will see
    questions_to_show = models.PositiveIntegerField(
        default=5,
        validators=[MinValueValidator(1)],
        verbose_name="Number of Questions to Display"
    )

    starts_at = models.DateTimeField(null=True, blank=True)

    ends_at = models.DateTimeField(null=True, blank=True)

    total_marks = models.PositiveIntegerField(default=0)

    pass_mark = models.PositiveIntegerField(default=0)

    is_published = models.BooleanField(default=False)

    allow_retake = models.BooleanField(default=False)

    show_result_immediately = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):

        if not self.code or not self.code.strip():
            self.code = f"QUIZ-{uuid.uuid4().hex[:12].upper()}"

        if not self.slug:
            base_slug = slugify(self.title) or "quiz"
            self.slug = base_slug

            counter = 1

            while Quiz.objects.filter(
                slug=self.slug
            ).exclude(pk=self.pk).exists():

                self.slug = f"{base_slug}-{counter}"
                counter += 1

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.code} - {self.title}"

    @property
    def is_open(self):
        now = timezone.now()

        return (
            self.is_published
            and (not self.starts_at or now >= self.starts_at)
            and (not self.ends_at or now <= self.ends_at)
        )


class Question(models.Model):
    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="questions"
    )

    text = models.TextField()

    marks = models.PositiveIntegerField(default=1)

    position = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.text[:80]


class Option(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="options"
    )

    text = models.TextField()

    is_correct = models.BooleanField(default=False)

    label = models.CharField(max_length=5, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.text[:60]



class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    text = models.TextField()
    marks = models.PositiveIntegerField(default=1)
    position = models.PositiveIntegerField(default=1)
    class Meta:
        ordering = ["position", "id"]
    def __str__(self):
        return self.text[:80]

class Option(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="options")
    text = models.TextField()
    is_correct = models.BooleanField(default=False)
    label = models.CharField(max_length=5, blank=True)
    class Meta:
        ordering = ["id"]
    def __str__(self):
        return self.text[:60]
