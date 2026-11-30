from django.urls import path
from . import views

app_name = 'cover_letters'

urlpatterns = [
    path('', views.cover_letter_list_view, name='list'),
    path('create/', views.cover_letter_create_view, name='create'),
    path('<int:letter_id>/edit/', views.cover_letter_edit_view, name='edit'),
    path('<int:letter_id>/export/pdf/', views.export_pdf_view, name='export_pdf'),
    path('<int:letter_id>/export/docx/', views.export_docx_view, name='export_docx'),
    path('api/generate/', views.generate_cover_letter_api, name='api_generate'),
]
