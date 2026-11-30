from django.urls import path
from . import views

app_name = 'templates_manager'

urlpatterns = [
    path('', views.template_gallery_view, name='gallery'),
    path('api/select/', views.select_template_api, name='api_select'),
    path('api/preview/<slug:code>/', views.template_preview_api, name='api_preview'),
    path('api/favorite/<int:template_id>/', views.toggle_favorite_api, name='toggle_favorite'),
    path('<slug:code>/', views.template_detail_view, name='detail'),
]
