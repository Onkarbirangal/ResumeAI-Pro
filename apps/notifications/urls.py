from django.urls import path
from . import views

app_name = 'notifications'

urlpatterns = [
    path('', views.notifications_list_view, name='list'),
    path('api/mark-read/<int:notification_id>/', views.mark_read_api, name='mark_read'),
    path('api/mark-all-read/', views.mark_all_read_api, name='mark_all_read'),
]
