import asyncio
import os
import json # Добавлено: импортируем json для парсинга и валидации
from gemini_processor_batch import GeminiTextProcessor

# Определение файла контрольной точки для сохранения прогресса
CHECKPOINT_FILE = 'progress.txt'

# Параметры для повторных попыток обработки пачки
MAX_BATCH_RETRIES = 7 # Максимальное количество попыток обработки одной пачки
BATCH_RETRY_DELAY_SECONDS = 30 # Задержка между повторными попытками в секундах

# Ожидаемые ключи (поля) в JSON-объектах, строго в соответствии с инструкциями
# Используем Set для быстрого поиска и сравнения
EXPECTED_JSON_KEYS = {
    "артикул товара",
    "тип изделия",
    "наименование товара",
    "единицы измерения",
    "ширина",
    "высота",
    "длина",
    "толщина",
    "радиус",
    "диаметр",
    "размер резьбы",
    "угол поворота",
    "минимальная ширина",
    "максимальная ширина",
    "перфорация",
    "тип покрытия/материал",
    "ГОСТ",
    "применимость / совместимость",
    "прочие характеристики"
}

def read_checkpoint():
    """Читает из файла контрольной точки индекс строки, с которой нужно продолжить."""
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, 'r') as f:
            try:
                # Индекс, с которого начинается СЛЕДУЮЩАЯ пачка
                last_processed_line_index = int(f.read().strip())
                return last_processed_line_index
            except ValueError:
                print(f"Предупреждение: Файл '{CHECKPOINT_FILE}' поврежден или содержит неверные данные. Начинаем с начала.")
                return 0
    return 0

def write_checkpoint(line_index):
    """Записывает в файл контрольной точки индекс строки, с которой нужно продолжить."""
    with open(CHECKPOINT_FILE, 'w') as f:
        f.write(str(line_index))

def validate_batch_json_output(json_string: str, expected_keys: set) -> bool:
    """
    Валидирует JSON-строку, полученную от модели, на соответствие ожидаемому формату.
    Проверяет:
    1. Что строка не пуста.
    2. Что это валидный JSON-список объектов.
    3. Что каждый объект в списке является словарем.
    4. Что каждый словарь содержит ТОЛЬКО ожидаемые ключи (без лишних)
       и содержит ВСЕ ожидаемые ключи (без пропусков).

    Args:
        json_string (str): JSON-строка, содержащая содержимое списка JSON-объектов
                           (без внешних [] и ```json). Например: '{"k1":"v1"}, {"k2":"v2"}'
        expected_keys (set): Множество ожидаемых ключей в каждом объекте JSON.

    Returns:
        bool: True, если JSON валиден и соответствует формату, False в противном случае.
    """
    if not json_string.strip(): # Проверка на пустую строку или строку из пробелов
        print("    [Валидация] Ошибка: Получена пустая JSON-строка от модели.")
        return False

    try:
        # GeminiTextProcessor возвращает содержимое БЕЗ внешних []
        # Для парсинга как валидного JSON-массива, оборачиваем строку в []
        parsed_data = json.loads(f"[{json_string}]")

        if not isinstance(parsed_data, list):
            print(f"    [Валидация] Ошибка: Распарсенные данные не являются списком. Тип: {type(parsed_data)}")
            return False

        if not parsed_data: # Если список пустой, это может быть корректно для некоторых случаев,
                            # но для обработки пачки ожидается хотя бы один элемент.
            print("    [Валидация] Предупреждение: Распарсенный JSON-список пуст. Возможно, модель не обработала позиции.")
            # В зависимости от требований, это может быть ошибкой или нет.
            # Если пачка входных данных была непустой, а модель вернула пустой список, это, скорее всего, ошибка.
            # Для строгой валидации, если ожидаются объекты, это будет False.
            # Для более гибкого поведения, если пустой список допустим, это True.
            # Пока что, если входная пачка непустая, а выходная пустая, считаем ошибкой.
            # Однако, если входная пачка была пустой (уже обрабатывается в главном цикле),
            # то пустой выход - нормально. Здесь мы проверяем *выход* модели.
            # Если модель ничего не вернула, это ошибка.
            return False


        for item in parsed_data:
            if not isinstance(item, dict):
                print(f"    [Валидация] Ошибка: Элемент в списке не является словарем. Тип: {type(item)}")
                return False

            item_keys = set(item.keys())
            
            # Проверка на "лишние" ключи
            extra_keys = item_keys - expected_keys
            if extra_keys:
                print(f"    [Валидация] Ошибка: Обнаружены неожиданные/лишние ключи в JSON-объекте: {extra_keys}")
                return False
            
            # Проверка на "недостающие" ключи (если все поля должны быть всегда, даже с null)
            missing_keys = expected_keys - item_keys
            if missing_keys:
                print(f"    [Валидация] Ошибка: Отсутствуют ожидаемые ключи в JSON-объекте: {missing_keys}")
                return False

        print("    [Валидация] Успешно: JSON-вывод соответствует ожидаемой схеме.")
        return True

    except json.JSONDecodeError as e:
        print(f"    [Валидация] Ошибка: Некорректный JSON-формат. Детали: {e}")
        return False
    except Exception as e:
        print(f"    [Валидация] Произошла непредвиденная ошибка во время валидации JSON: {e}")
        return False

async def main():
    """
    Основная функция-оркестратор:
    1. Читает строки из Price.txt пачками.
    2. Создает/очищает input.txt и записывает в него текущую пачку строк.
    3. Запускает обработку файла input.txt через GeminiTextProcessor.
    4. Результат добавляется в output.txt.
    5. Поддерживает возобновление обработки с последней корректно обработанной пачки.
    """
    
    # --- Шаг 1: Определение имен файлов ---
    price_source_file = 'Price.txt'
    processing_input_file = 'input.txt'
    processing_output_file = 'output.txt'
    BATCH_SIZE = 45 # Количество строк в одной пачке для обработки за один раз

    print(f"Запуск скрипта-конвертера...")

    # --- Шаг 2: Чтение данных из Price.txt ---
    try:
        print(f"Чтение исходного файла '{price_source_file}'...")
        # Используем 'utf-16' для чтения файла, созданного в Windows
        with open(price_source_file, 'r', encoding='utf-16') as f:
            lines = f.readlines()
        
        if not lines:
            print("Ошибка: Исходный файл 'Price.txt' пуст. Обработка невозможна.")
            return

        total_lines = len(lines)
        print(f"Всего строк в '{price_source_file}': {total_lines}")

    except FileNotFoundError:
        print(f"Ошибка: Файл '{price_source_file}' не найден в корневой папке. Пожалуйста, убедитесь, что он существует.")
        return
    except UnicodeError as e:
        print(f"Критическая ошибка кодировки при чтении файла '{price_source_file}': {e}")
        print("Файл может иметь кодировку, отличную от UTF-8 или UTF-16, или быть поврежден.")
        return

    # --- Шаг 3: Определение точки возобновления и подготовка output.txt ---
    start_line_index = read_checkpoint() # Получаем индекс строки, с которой нужно начать
    
    # Определяем, требуется ли фактическая обработка пачек
    processing_needed = start_line_index < total_lines

    # --- Управление открывающей скобкой и флагом для запятых ---
    if start_line_index == 0:
        # Если начинаем с нуля, очищаем output.txt и записываем открывающую скобку '['
        print(f"Начинаем новую обработку. Очистка файла '{processing_output_file}' и запись открывающей скобки '['...")
        with open(processing_output_file, 'w', encoding='utf-8') as f:
            f.write("[\n") 
        # Если начинаем с нуля, первый фрагмент JSON не требует ведущей запятой
        needs_leading_comma_for_this_batch = False
    elif not processing_needed:
        # Если контрольная точка указывает, что все уже обработано (start_line_index >= total_lines)
        print(f"Информация: Согласно контрольной точке ({start_line_index}), все строки ({total_lines}) из '{price_source_file}' уже были обработаны.")
        print(f"Проверка и завершение файла '{processing_output_file}'...")
        # Убедимся, что output.txt корректно закрыт
        try:
            with open(processing_output_file, 'a', encoding='utf-8') as output_f:
                # Простая эвристическая проверка, чтобы избежать повторной записи ']'
                output_f.seek(0, os.SEEK_END) # Переходим в конец файла
                # Читаем последние несколько символов
                output_f.seek(max(0, output_f.tell() - 10), os.SEEK_SET) 
                last_content = output_f.read()
                if ']' not in last_content:
                    output_f.write("\n]\n")
                    print("Закрывающая скобка ']' успешно добавлена.")
        except Exception as e:
            print(f"Предупреждение: Не удалось проверить/добавить закрывающую скобку в '{processing_output_file}': {e}")

        # Удаляем файл контрольной точки, так как обработка завершена
        if os.path.exists(CHECKPOINT_FILE):
            os.remove(CHECKPOINT_FILE)
            print(f"Файл '{CHECKPOINT_FILE}' удален, так как обработка полностью завершена.")
        
        print(f"Всего строк в Price.txt: {total_lines}")
        print("Обработка завершена.")
        return # Завершаем выполнение скрипта
    else:
        # Если возобновляем, и есть строки для обработки
        print(f"Возобновление обработки с {start_line_index} строки ({start_line_index // BATCH_SIZE + 1}-я пачка).")
        needs_leading_comma_for_this_batch = True

    # --- Шаг 4: Конфигурация обработчика Gemini ---
    # Мы не инициализируем процессор здесь, он будет инициализироваться на каждой попытке
    print("\nНастройка параметров для обработчика Gemini...")
    factual_config = {
        "temperature": 0.1,
    }
    
    # --- Шаг 5: Обработка файла пачками ---
    current_batch_number = start_line_index // BATCH_SIZE + 1 
    
    # Открываем файл output.txt один раз в режиме добавления для всего процесса обработки пачек
    # Файл output_f будет открыт на протяжении всего цикла обработки пачек
    with open(processing_output_file, 'a', encoding='utf-8') as output_f:
        for i in range(start_line_index, total_lines, BATCH_SIZE):
            positions_to_process = lines[i : i + BATCH_SIZE]
            
            # Пункт 1: Корректная обработка пачек с количеством позиций менее BATCH_SIZE.
            if not positions_to_process:
                print(f"Информация: Пачка, начинающаяся с {i} строки, пуста. (Возможно, конец файла). Пропускаем.")
                continue 

            print(f"\nОбработка пачки {current_batch_number} (строки {i} - {min(i + BATCH_SIZE, total_lines) - 1} из {total_lines})...")
            
            retries = 0
            batch_processed_successfully = False

            while retries < MAX_BATCH_RETRIES:
                try:
                    # **Ключевое изменение: Пересоздаем экземпляр GeminiTextProcessor для каждой попытки.**
                    # Это гарантирует, что любое "старое" состояние соединения с API сбросится.
                    if retries > 0: # Выводим сообщение о переинициализации только при повторных попытках
                        print(f"Переинициализация GeminiTextProcessor для попытки {retries + 1}...")
                    
                    # Инициализируем процессор внутри цикла повторных попыток
                    processor = GeminiTextProcessor(generation_config=factual_config)
                    
                    # Подготовка файла input.txt для текущей пачки
                    with open(processing_input_file, 'w', encoding='utf-8') as f:
                        f.writelines(positions_to_process)
                    
                    print(f"Отправка данных из '{processing_input_file}' на анализ. Попытка {retries + 1}/{MAX_BATCH_RETRIES}. Ожидайте...")
                    
                    # GeminiTextProcessor теперь возвращает содержимое JSON-массива (без внешних [])
                    batch_json_content = await processor.process_text_from_file(processing_input_file)
                    
                    # --- Шаг валидации: Контроллер проверяет вывод модели ---
                    print(f"Проведение валидации JSON-вывода для пачки {current_batch_number}...")
                    is_valid_output = validate_batch_json_output(batch_json_content, EXPECTED_JSON_KEYS)

                    if not is_valid_output:
                        # Если валидация не прошла, вызываем исключение, чтобы попасть в блок except
                        # и запустить механизм повторных попыток.
                        raise ValueError("Вывод модели не соответствует ожидаемому JSON-формату (ошибки валидации).")
                    
                    # Если валидация прошла успешно, записываем данные
                    if batch_json_content.strip(): 
                        if needs_leading_comma_for_this_batch:
                            output_f.write(",\n") # Добавляем запятую перед новым фрагментом JSON
                        
                        output_f.write(batch_json_content)
                        output_f.flush() # Принудительная запись данных на диск

                        # После успешной записи первого фрагмента, все последующие будут нуждаться в запятой
                        needs_leading_comma_for_this_batch = True
                    else:
                        print(f"Предупреждение: Модель вернула пустое или некорректное содержимое для пачки {current_batch_number}, но валидация прошла (что указывает на возможный пустой, но синтаксически корректный JSON). Пропускаем запись этой пачки в output.txt.")

                    print(f"Пачка {current_batch_number} успешно обработана и добавлена в '{processing_output_file}'.")
                    
                    # Сохранение контрольной точки после успешной обработки пачки
                    next_start_line_index = i + BATCH_SIZE
                    write_checkpoint(next_start_line_index)
                    print(f"Прогресс сохранен: следующая пачка начнется с {next_start_line_index} строки.")
                    
                    batch_processed_successfully = True # Устанавливаем флаг успешного выполнения
                    break # Выход из цикла повторных попыток, если пачка успешно обработана И валидна

                except Exception as e:
                    retries += 1
                    print(f"Ошибка при обработке/валидации пачки {current_batch_number} (попытка {retries}/{MAX_BATCH_RETRIES}): {e}")
                    if retries < MAX_BATCH_RETRIES:
                        print(f"Повторная попытка через {BATCH_RETRY_DELAY_SECONDS} секунд...")
                        await asyncio.sleep(BATCH_RETRY_DELAY_SECONDS)
                    else:
                        print(f"\nВсе {MAX_BATCH_RETRIES} попыток для пачки {current_batch_number} провалились после валидации.")
                        print(f"Обработка остановлена. При следующем запуске скрипт возобновит работу с этой пачки (строка {i}).")
                        return # Если все попытки для пачки неудачны, завершаем выполнение скрипта.

            current_batch_number += 1

        # --- Шаг 6: Завершение ---
        # Запись закрывающей скобки ']' в конце всего процесса
        output_f.write("\n]\n") 

    print(f"\nВсего строк в Price.txt: {total_lines}")
    print(f"Обработка завершена. Все результаты добавлены в файл '{processing_output_file}'.")
    
    # Очищаем файл контрольной точки после полного успешного завершения обработки
    if os.path.exists(CHECKPOINT_FILE):
        os.remove(CHECKPOINT_FILE)
        print(f"Файл '{CHECKPOINT_FILE}' удален, так как обработка полностью завершена.")


# --- Точка входа для запуска скрипта ---
if __name__ == "__main__":
    asyncio.run(main())