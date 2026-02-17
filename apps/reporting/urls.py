from django.urls import path

from . import views

app_name = 'reporting'

urlpatterns = [
    path('profit/', views.profit_report, name='profit_report'),
]
