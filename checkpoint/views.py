import json
import base64
import cv2
import numpy as np
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Employee, AccessLog


def check_white_color(roi):
    """Анализ наличия плотного белого цвета в выделенной зоне кадра"""
    if roi is None or roi.size == 0:
        return False

    # Переводим в HSV для стабильной детекции при разном освещении
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

    # Строгий диапазон для белой ткани (исключаем серые/тусклые стены)
    lower_white = np.array([0, 0, 160])
    upper_white = np.array([180, 45, 255])

    mask = cv2.inRange(hsv, lower_white, upper_white)

    # Считаем процент белых пикселей
    white_ratio = np.sum(mask == 255) / mask.size

    print(f"[ОТЛАДКА] Процент белого в фокусе: {white_ratio * 100:.2f}%")

    # Требуем минимум 18% заполнения зоны чистым белым цветом
    return white_ratio > 0.18


# 1. ГЛАВНАЯ СТРАНИЦА: СТРОГАЯ ИДЕНТИФИКАЦИЯ И ПРОВЕРКА ПО БАЗЕ
def index(request):
    error_message = None
    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        id_number = request.POST.get('id_number', '').strip()
        temperature = request.POST.get('temperature', '').strip()

        # Ищем сотрудника строго по ID
        employee = Employee.objects.filter(id_number=id_number).first()

        if not employee:
            # Если не нашли — выводим красивую ошибку, к камере не пускаем
            error_message = f"Ошибка: Сотрудник с ID '{id_number}' не зарегистрирован в базе клиники!"
        else:
            # Если нашли — берем ФИО из базы, сохраняем в сессию и пускаем дальше
            request.session['reg_full_name'] = employee.full_name
            request.session['reg_id_number'] = employee.id_number
            request.session['reg_temperature'] = float(temperature) if temperature else 36.6
            return redirect('scanner')

    return render(request, 'index.html', {'error_message': error_message})


# 2. СТРАНИЦА АВТОМАТИЧЕСКОГО СКАНИРОВАНИЯ
def scanner(request):
    if 'reg_id_number' not in request.session:
        return redirect('index')
    return render(request, 'scanner.html')


# 3. СТРАНИЦА РЕЗУЛЬТАТА ПРОВЕРКИ
def result_page(request, log_id):
    log_entry = get_object_or_404(AccessLog, id=log_id)
    return render(request, 'result.html', {'log': log_entry})


# 4. СТРАНИЦА КАРТОЧЕК: ПРОСМОТР И ДОБАВЛЕНИЕ
def employee_list(request):
    error_message = None
    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        id_number = request.POST.get('id_number', '').strip()
        position = request.POST.get('position', 'NURSE')

        if full_name and id_number:
            exists = Employee.objects.filter(id_number=id_number).exists()
            if not exists:
                Employee.objects.create(id_number=id_number, full_name=full_name, position=position)
                return redirect('employee_list')
            else:
                error_message = f"Сотрудник с ID {id_number} уже существует!"

    employees = Employee.objects.all().order_by('full_name')
    return render(request, 'employees.html', {'employees': employees, 'error_message': error_message})


# ФУНКЦИЯ УДАЛЕНИЯ СОТРУДНИКА С КАРТОЧКИ
def delete_employee(request, employee_id):
    if request.method == 'POST':
        employee = get_object_or_404(Employee, id=employee_id)
        employee.delete()
    return redirect('employee_list')


# 5. СТРАНИЦА АРХИВА ВСЕХ ЛОГОВ КЛИНИКИ
def log_archive(request):
    logs = AccessLog.objects.select_related('employee').all()
    return render(request, 'logs.html', {'logs': logs})


# АПИ-ОБРАБОТЧИК АВТОМАТИЧЕСКОГО СТРИМА КАМЕРЫ (ТВОЯ РОДНАЯ ЛОГИКА)
@csrf_exempt
def process_auto_stream(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error'})

    try:
        data = json.loads(request.body)
        image_data = data.get('image', '')

        if not image_data or ';base64,' not in image_data:
            return JsonResponse({'status': 'searching'})

        id_number = request.session.get('reg_id_number')
        temperature = request.session.get('reg_temperature', 36.6)

        if not id_number:
            return JsonResponse({'status': 'error', 'message': 'Сессия устарела'})

        # Декодируем base64 снимок в матрицу OpenCV
        format, imgstr = image_data.split(';base64,')
        image_bytes = base64.b64decode(imgstr)
        nparr = np.frombuffer(image_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if frame is None:
            return JsonResponse({'status': 'searching'})

        h, w, _ = frame.shape

        # --- КРОП СТРОГО ПО ЦЕНТРУ ---
        x_start = int(w * 0.30)
        x_end = int(w * 0.70)

        print("\n--- СКАНИРОВАНИЕ ЦЕНТРАЛЬНЫХ ЗОН ---")

        # 1. Зона чепчика
        cap_roi = frame[int(h * 0.05):int(h * 0.32), x_start:x_end]
        print("[ЧЕПЧИК]", end=" ")
        has_cap = check_white_color(cap_roi)

        # 2. Зона халата
        gown_roi = frame[int(h * 0.45):int(h * 0.92), x_start:x_end]
        print("[ХАЛАТ]", end=" ")
        has_gown = check_white_color(gown_roi)

        # Логика допуска клиники
        temp_ok = 35.5 <= temperature <= 37.1
        access_granted = temp_ok and has_cap and has_gown

        denial_reason = None
        if not access_granted:
            if not temp_ok:
                denial_reason = f"Недопустимая температура ({temperature} °C)"
            elif not has_cap and not has_gown:
                denial_reason = "Отсутствуют чепчик и халат"
            elif not has_cap:
                denial_reason = "Отсутствует защитный чепчик"
            elif not has_gown:
                denial_reason = "Отсутствует санитарный халат"

        # Так как сотрудник точно есть в базе (проверен при входе), берем его объект
        employee = Employee.objects.get(id_number=id_number)

        log_entry = AccessLog.objects.create(
            employee=employee,
            temperature=temperature,
            has_cap=has_cap,
            has_gown=has_gown,
            is_allowed=access_granted,
            denial_reason=denial_reason
        )

        return JsonResponse({
            'status': 'redirect',
            'redirect_url': f'/result/{log_entry.id}/'
        })

    except Exception as e:
        print(f"Ошибка: {e}")
        return JsonResponse({'status': 'searching'})


from django.shortcuts import render
from .models import Employee, AccessLog
from django.utils import timezone
from datetime import timedelta
from django.db.models import Count, Q


def dashboard_view(request):
    # 1. Считаем данные для верхних карточек-виджетов
    total_employees = Employee.objects.filter(is_active=True).count()

    today = timezone.now().date()
    today_logs = AccessLog.objects.filter(timestamp__date=today)

    total_checks_today = today_logs.count()
    allowed_today = today_logs.filter(is_allowed=True).count()
    denied_today = today_logs.filter(is_allowed=False).count()

    # Последние 5 проверок для таблицы "Последние проверки"
    recent_logs = AccessLog.objects.select_related('employee').order_by('-timestamp')[:5]

    # 2. Собираем статистику за последние 7 дней для графика
    days_labels = []
    allowed_data = []
    denied_data = []

    for i in range(6, -1, -1):
        target_date = today - timedelta(days=i)
        # Форматируем дату для графика (например: "20 мая")
        # Чтобы не настраивать локали, сделаем простой формат через strftime или обычный вывод дня/месяца
        months = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
        date_str = f"{target_date.day} {months[target_date.month - 1]}"
        days_labels.append(date_str)

        # Считаем количество допущенных и недопущенных за этот день
        day_logs = AccessLog.objects.filter(timestamp__date=target_date)
        allowed_data.append(day_logs.filter(is_allowed=True).count())
        denied_data.append(day_logs.filter(is_allowed=False).count())

    context = {
        'total_employees': total_employees,
        'allowed_today': allowed_today,
        'denied_today': denied_today,
        'total_checks_today': total_checks_today,
        'recent_logs': recent_logs,
        # Данные для графика передаем в контекст
        'days_labels': days_labels,
        'allowed_data': allowed_data,
        'denied_data': denied_data,
    }
    return render(request, 'dashboard.html', context)



# Было: def result_view(request, log_id):
# Надо сделать:

def result(request, log_id):
    log_item = get_object_or_404(AccessLog.objects.select_related('employee'), id=log_id)
    context = {
        'log': log_item
    }
    return render(request, 'result.html', context)