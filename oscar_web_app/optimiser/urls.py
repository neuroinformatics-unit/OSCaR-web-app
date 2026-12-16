from django.urls import path
from django.views.generic import TemplateView

from . import views

app_name = "optimiser"
urlpatterns = [
    path("", views.breeding_plan, name="breeding_plan"),
    path("line_changed", views.line_changed, name="line_changed"),
    path(
        "stock_method_changed", views.stock_method_changed, name="stock_method_changed"
    ),
    path("run_optimisation", views.run_optimisation, name="run_optimisation"),
    path(
        "line_stats",
        views.line_statistics,
        name="line_stats",
    ),
    path(
        "validation",
        TemplateView.as_view(template_name="optimiser/validation.html"),
        name="validation",
    ),
    path(
        "rules",
        TemplateView.as_view(template_name="optimiser/rules.html"),
        name="rules",
    ),
]
