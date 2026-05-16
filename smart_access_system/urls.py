from django.urls import path
from checkpoint import views

urlpatterns = [
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('', views.index, name='index'),  # или views.index_view в зависимости от того, что ты выбрал на прошлом шаге
    path('scanner/', views.scanner, name='scanner'),
    path('process_auto_stream/', views.process_auto_stream, name='process_auto_stream'),
    path('employees/', views.employee_list, name='employee_list'),
    path('employees/delete/<int:employee_id>/', views.delete_employee, name='delete_employee'),
    path('logs/', views.log_archive, name='log_archive'),

    # ВОТ ЭТОТ МАРШРУТ НУЖНО ДОБАВИТЬ:
    path('result/<int:log_id>/', views.result, name='result_view'),
]