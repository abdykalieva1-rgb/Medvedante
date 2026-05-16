from django.contrib import admin
from .models import Employee, AccessLog


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    # Какие колонки показывать в списке сотрудников
    list_display = ('id_number', 'full_name', 'position', 'is_active')

    # Правая панель фильтрации
    list_filter = ('position', 'is_active')

    # Поиск по ФИО и табельному номеру
    search_fields = ('full_name', 'id_number')

    # Возможность быстро переключать активность прямо из списка
    list_editable = ('is_active',)


@admin.register(AccessLog)
class AccessLogAdmin(admin.ModelAdmin):
    # Колонки для логов (время, кто шел, его температура и вердикт)
    list_display = ('get_time', 'employee', 'temperature', 'is_allowed', 'denial_reason')

    # Фильтры для логов
    list_filter = ('is_allowed', 'timestamp')

    # Поиск по имени сотрудника внутри логов и по причине отказа
    search_fields = ('employee__full_name', 'denial_reason')

    # Запрещаем редактировать логи вручную из админки (чтобы никто не подтасовал результаты)
    readonly_fields = ('employee', 'timestamp', 'temperature', 'has_cap', 'has_gown', 'is_allowed', 'denial_reason')

    # Красивое отображение времени в списке
    def get_time(self, obj):
        return obj.timestamp.strftime('%d.%m.%Y %H:%M:%S')

    get_time.short_description = 'Дата и время проверки'