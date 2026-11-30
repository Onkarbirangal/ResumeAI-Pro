from django.urls import path
from . import views

app_name = 'resume_import'

urlpatterns = [
    path('', views.import_landing_view, name='index'),
    path('confirm/<int:import_id>/', views.import_confirm_view, name='confirm'),
]
