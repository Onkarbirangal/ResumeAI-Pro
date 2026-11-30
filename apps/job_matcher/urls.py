from django.urls import path
from . import views

app_name = 'job_matcher'

urlpatterns = [
    path('', views.job_matcher_view, name='index'),
    path('match/<int:match_id>/', views.match_detail_view, name='detail'),
    path('match/<int:match_id>/save-tailored/', views.save_tailored_version_view, name='save_tailored'),
    path('api/match/', views.run_match_api, name='api_match'),
]
