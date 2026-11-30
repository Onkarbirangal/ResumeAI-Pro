from django.urls import path
from . import views

app_name = 'ats_analyzer'

urlpatterns = [
    path('', views.ats_checker_view, name='index'),
    path('analyze/<int:resume_id>/', views.analyze_resume_view, name='analyze_resume'),
    path('results/<int:analysis_id>/', views.analysis_result_view, name='results'),
    path('api/upload-and-check/', views.ats_upload_api, name='api_upload'),
]
