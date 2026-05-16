from django.db import models
from django.utils import timezone

class Employee(models.Model):
    POSITION_CHOICES = [
        ('SURGEON', 'Хирург'),
        ('NURSE', 'Медсестра / Медбрат'),
        ('ANESTHESIOLOGIST', 'Анестезиолог'),
        ('THERAPIST', 'Терапевт'),
        ('LAB_TECH', 'Лаборант'),
    ]

    full_name = models.CharField(max_length=255, verbose_name="ФИО Сотрудника")
    id_number = models.CharField(max_length=50, unique=True, verbose_name="Табельный номер")
    position = models.CharField(max_length=50, choices=POSITION_CHOICES, default='NURSE', verbose_name="Должность")
    is_active = models.BooleanField(default=True, verbose_name="Доступ разрешен")
    photo_url = models.CharField(max_length=500, blank=True, null=True, verbose_name="Ссылка на фото")

    def __str__(self):
        return f"{self.full_name} ({self.get_position_display()})"

    class Meta:
        verbose_name = "Сотрудник"
        verbose_name_plural = "Сотрудники"


class AccessLog(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='logs', verbose_name="Сотрудник")
    timestamp = models.DateTimeField(default=timezone.now, verbose_name="Время проверки")
    temperature = models.FloatField(verbose_name="Температура (°C)")
    has_cap = models.BooleanField(verbose_name="Наличие чепчика")
    has_gown = models.BooleanField(verbose_name="Наличие халата")
    is_allowed = models.BooleanField(verbose_name="Вердикт: Допущен")
    denial_reason = models.CharField(max_length=255, blank=True, null=True, verbose_name="Причина отказа")

    def __str__(self):
        status = "ДОПУЩЕН" if self.is_allowed else "ОТКАЗ"
        return f"{self.employee.full_name} - {self.timestamp.strftime('%d.%m.%Y %H:%M')} [{status}]"

    class Meta:
        verbose_name = "Лог проверки"
        verbose_name_plural = "Логи доступа"
        ordering = ['-timestamp']