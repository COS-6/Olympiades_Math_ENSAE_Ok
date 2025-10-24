from django.urls import path
from . import views

app_name = 'grading'

urlpatterns = [
    path('', views.grading_dashboard, name='dashboard'),
    path('add/', views.add_note, name='add_note'),
    path('<int:pk>/edit/', views.edit_note, name='edit_note'),
    path('<int:pk>/delete/', views.delete_note, name='delete_note'),
    path('my-notes/', views.my_notes, name='my_notes'),
]
