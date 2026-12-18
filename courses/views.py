from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from .models import Course
from .forms import CourseForm
from examinations.models import Quiz

def home(request):
    courses = Course.objects.filter(is_published=True)
    return render(request, "students/home.html", {"courses": courses})

@login_required
def coordinator_dashboard(request):
    courses = Course.objects.filter(created_by=request.user)
    quiz_count = Quiz.objects.filter(course__created_by=request.user).count()
    return render(request, "coordinator/dashboard.html", {"courses": courses, "quiz_count": quiz_count})

@login_required
def course_create(request):
    form = CourseForm(request.POST or None)
    if form.is_valid():
        obj = form.save(commit=False)
        obj.created_by = request.user
        obj.save()
        return redirect("coordinator_dashboard")
    return render(request, "shared/form.html", {"form": form, "heading": "Create course"})

@login_required
def course_edit(request, pk):
    course = get_object_or_404(Course, pk=pk, created_by=request.user)
    form = CourseForm(request.POST or None, instance=course)
    if form.is_valid():
        form.save()
        return redirect("coordinator_dashboard")
    return render(request, "shared/form.html", {"form": form, "heading": "Edit course"})


def course_detail(request, slug):
    course = get_object_or_404(
        Course,
        slug=slug,
        is_published=True
    )

    quizzes = course.quizzes.filter(
        is_published=True
    ).order_by("-created_at")

    context = {
        "course": course,
        "quizzes": quizzes,
    }

    return render(request, "students/course_detail.html", context)