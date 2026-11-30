from django.urls import path
from . import views

app_name = 'ai_assistant'

urlpatterns = [
    path('', views.ai_assistant_view, name='index'),
    path('api/generate/', views.ai_generate_api, name='api_generate'),
    path('api/improve/', views.ai_improve_api, name='api_improve'),
]
