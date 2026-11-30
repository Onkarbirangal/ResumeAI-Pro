from django.urls import path
from . import views

app_name = 'resumes'

urlpatterns = [
    path('', views.resume_list_view, name='list'),
    path('create/', views.resume_create_view, name='create'),
    path('<int:resume_id>/edit/', views.resume_edit_view, name='edit'),
    path('<int:resume_id>/preview/', views.resume_preview_view, name='preview'),
    path('<int:resume_id>/switch-template/', views.resume_switch_template_api, name='switch_template'),
    path('<int:resume_id>/change-template/', views.resume_switch_template_api, name='change_template'),
    path('<int:resume_id>/export/pdf/', views.resume_export_pdf_view, name='export_pdf'),
    path('<int:resume_id>/download-pdf/', views.resume_export_pdf_view, name='download_pdf'),
    path('<int:resume_id>/export/docx/', views.resume_export_docx_view, name='export_docx'),
    path('<int:resume_id>/duplicate/', views.resume_duplicate_view, name='duplicate'),
    path('<int:resume_id>/rename/', views.resume_rename_view, name='rename'),
    path('<int:resume_id>/archive/', views.resume_archive_view, name='archive'),
    path('<int:resume_id>/unarchive/', views.resume_unarchive_view, name='unarchive'),
    path('<int:resume_id>/save-version/', views.resume_save_version_view, name='save_version'),
    path('<int:resume_id>/delete/', views.resume_delete_view, name='delete'),
    path('api/save/', views.resume_autosave_api, name='api_save'),
    path('api/<int:resume_id>/data/', views.resume_data_api, name='api_data'),
]
