from django.urls import path
from . import views

app_name = 'support'

urlpatterns = [
    path('', views.support_home_view, name='home'),
    path('contact/', views.contact_submit_view, name='contact'),
    path('feedback/', views.feedback_submit_view, name='feedback'),
    path('tickets/', views.tickets_list_view, name='tickets'),
    path('tickets/new/', views.create_ticket_view, name='create_ticket'),
    path('tickets/<str:ticket_id>/', views.ticket_detail_view, name='ticket_detail'),
]
