from django.urls import path
from . import views

app_name = 'students'

urlpatterns = [
    path('list/', views.student_list, name='list'),
    path('add/', views.add_student, name='add'),
    path('<int:pk>/', views.student_detail, name='detail'),
    path('<int:pk>/edit/', views.edit_student, name='edit'),
    path('<int:pk>/delete/', views.delete_student, name='delete'),
    path('<int:pk>/validate/', views.validate_student, name='validate'),
    path('<int:pk>/reject/', views.reject_student, name='reject'),
]
