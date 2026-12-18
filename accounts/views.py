from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import render, redirect

def register(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("coordinator_dashboard")
    else:
        form = UserCreationForm()
    return render(request, "accounts/form.html", {"form": form, "heading": "Coordinator registration"})

def login_view(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect("coordinator_dashboard")
    else:
        form = AuthenticationForm(request)
    return render(request, "accounts/form.html", {"form": form, "heading": "Coordinator login"})

def logout_view(request):
    logout(request)
    return redirect("home")
