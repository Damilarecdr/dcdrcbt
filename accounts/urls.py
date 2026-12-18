from django.urls import path
from . import views
urlpatterns = [
    path("coordinator/register/", views.register, name="coordinator_register"),
    path("coordinator/login/", views.login_view, name="coordinator_login"),
    path("coordinator/logout/", views.logout_view, name="coordinator_logout"),
]
