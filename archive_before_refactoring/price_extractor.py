import asyncio
import os
import json 
import datetime # Импортируем для отметки времени в логе
from gemini_processor_batch import GeminiTextProcessor

# Определение файла контрольной точки для сохранения прогресса
CHECKPOINT_FILE = 'progress.txt'
# Определение файла лога
LOG_FILE = 'processing_log.txt'

# Параметры для повторных попыток обработки пачки
MAX_BATCH_RETRIES = 7 
BATCH_RETRY_DELAY_SECONDS = 30 

# Ожидаемые ключи (поля) в JSON-объектах, строго в соответствии с инструкциями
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

def log_message(message: str, log_file_handle):
    """Пишет сообщение в консоль и в лог-файл с отметкой времени."""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    full_message = f"[{timestamp}] {message}"
    print(full_message)
    if log_file_handle:
        log_file_handle.write(full_message + '\n')
        log_file_handle.flush() # Принудительная запись на диск

def read_checkpoint():
    """Читает из файла контрольной точки индекс строки, с которой нужно продолжить."""
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, 'r') as f:
            try:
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
    """
    if not json_string.strip(): 
        print("    [Валидация] Ошибка: Получена пустая JSON-строка от модели.")
        return False

    try:
        parsed_data = json.loads(f"[{json_string}]")

        if not isinstance(parsed_data, list):
            print(f"    [Валидация] Ошибка: Распарсенные данные не являются списком. Тип: {type(parsed_data)}")
            return False

        if not parsed_data: 
            print("    [Валидация] Предупреждение: Распарсенный JSON-список пуст. Возможно, модель не обработала позиции.")
            return False

        for item in parsed_data:
            if not isinstance(item, dict):
                print(f"    [Валидация] Ошибка: Элемент в списке не является словарем. Тип: {type(item)}")
                return False

            item_keys = set(item.keys())
            
            extra_keys = item_keys - expected_keys
            if extra_keys:
                print(f"    [Валидация] Ошибка: Обнаружены неожиданные/лишние ключи в JSON-объекте: {extra_keys}")
                return False
            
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
    BATCH_SIZE = 45 

    log_file_handle = None # Для лог-файла

    try:
        log_message("Запуск скрипта-конвертера...", log_file_handle)

        # --- Шаг 2: Чтение данных из Price.txt ---
        log_message(f"Чтение исходного файла '{price_source_file}'...", log_file_handle)
        try:
            with open(price_source_file, 'r', encoding='utf-16') as f:
                lines = f.readlines()
            
            if not lines:
                log_message("Ошибка: Исходный файл 'Price.txt' пуст. Обработка невозможна.", log_file_handle)
                return

            total_lines = len(lines)
            log_message(f"Всего строк в '{price_source_file}': {total_lines}", log_file_handle)

        except FileNotFoundError:
            log_message(f"Ошибка: Файл '{price_source_file}' не найден в корневой папке. Пожалуйста, убедитесь, что он существует.", log_file_handle)
            return
        except UnicodeError as e:
            log_message(f"Критическая ошибка кодировки при чтении файла '{price_source_file}': {e}", log_file_handle)
            log_message("Файл может иметь кодировку, отличную от UTF-8 или UTF-16, или быть поврежден.", log_file_handle)
            return

        # --- Шаг 3: Определение точки возобновления и подготовка output.txt и log.txt ---
        start_line_index = read_checkpoint() 
        
        # Переменные для итоговой статистики
        total_processed_batches = 0
        successful_batches = 0
        failed_batches = 0 # Количество пачек, которые провалились после всех попыток
        total_api_requests = 0
        
        # Открытие лог-файла
        if start_line_index == 0:
            # Новая обработка - перезаписываем лог
            log_file_handle = open(LOG_FILE, 'w', encoding='utf-8')
            log_message("--- Начало новой обработки ---", log_file_handle)
            log_message(f"Лог-файл '{LOG_FILE}' был перезаписан.", log_file_handle)
        else:
            # Возобновление - добавляем в лог
            log_file_handle = open(LOG_FILE, 'a', encoding='utf-8')
            log_message("--- Возобновление обработки ---", log_file_handle)
            log_message(f"Возобновление обработки с {start_line_index} строки.", log_file_handle)

        # Определяем, требуется ли фактическая обработка пачек
        processing_needed = start_line_index < total_lines

        # --- Управление открывающей скобкой и флагом для запятых ---
        if start_line_index == 0:
            log_message(f"Начинаем новую обработку. Очистка файла '{processing_output_file}' и запись открывающей скобки '['...", log_file_handle)
            with open(processing_output_file, 'w', encoding='utf-8') as f:
                f.write("[\n") 
            needs_leading_comma_for_this_batch = False
        elif not processing_needed:
            log_message(f"Информация: Согласно контрольной точке ({start_line_index}), все строки ({total_lines}) из '{price_source_file}' уже были обработаны.", log_file_handle)
            log_message(f"Проверка и завершение файла '{processing_output_file}'...", log_file_handle)
            try:
                with open(processing_output_file, 'a', encoding='utf-8') as output_f:
                    output_f.seek(0, os.SEEK_END) 
                    output_f.seek(max(0, output_f.tell() - 10), os.SEEK_SET) 
                    last_content = output_f.read()
                    if ']' not in last_content:
                        output_f.write("\n]\n")
                        log_message("Закрывающая скобка ']' успешно добавлена.", log_file_handle)
            except Exception as e:
                log_message(f"Предупреждение: Не удалось проверить/добавить закрывающую скобку в '{processing_output_file}': {e}", log_file_handle)

            if os.path.exists(CHECKPOINT_FILE):
                os.remove(CHECKPOINT_FILE)
                log_message(f"Файл '{CHECKPOINT_FILE}' удален, так как обработка полностью завершена.", log_file_handle)
            
            log_message(f"Всего строк в Price.txt: {total_lines}", log_file_handle)
            log_message("Обработка завершена.", log_file_handle)
            return 

        else:
            log_message(f"Возобновление обработки с {start_line_index} строки ({start_line_index // BATCH_SIZE + 1}-я пачка).", log_file_handle)
            needs_leading_comma_for_this_batch = True

        # --- Шаг 4: Конфигурация обработчика Gemini ---
        log_message("\nНастройка параметров для обработчика Gemini...", log_file_handle)
        factual_config = {
            "temperature": 0.1,
        }
        
        # --- Шаг 5: Обработка файла пачками ---
        with open(processing_output_file, 'a', encoding='utf-8') as output_f:
            for i in range(start_line_index, total_lines, BATCH_SIZE):
                current_batch_number = i // BATCH_SIZE + 1 # Пересчитываем номер пачки для каждой итерации
                positions_to_process = lines[i : i + BATCH_SIZE]
                
                if not positions_to_process:
                    log_message(f"Информация: Пачка, начинающаяся с {i} строки, пуста. (Возможно, конец файла). Пропускаем.", log_file_handle)
                    continue 

                log_message(f"\nОбработка пачки {current_batch_number} (строки {i} - {min(i + BATCH_SIZE, total_lines) - 1} из {total_lines})...", log_file_handle)
                
                retries = 0
                batch_processed_successfully = False
                batch_error_description = "Нет ошибки"

                while retries < MAX_BATCH_RETRIES:
                    try:
                        total_api_requests += 1 # Увеличиваем счетчик API-запросов
                        if retries > 0: 
                            log_message(f"Переинициализация GeminiTextProcessor для попытки {retries + 1}...", log_file_handle)
                        
                        processor = GeminiTextProcessor(generation_config=factual_config)
                        
                        with open(processing_input_file, 'w', encoding='utf-8') as f:
                            f.writelines(positions_to_process)
                        
                        log_message(f"Отправка данных из '{processing_input_file}' на анализ. Попытка {retries + 1}/{MAX_BATCH_RETRIES}. Ожидайте...", log_file_handle)
                        
                        batch_json_content = await processor.process_text_from_file(processing_input_file)
                        
                        log_message(f"Проведение валидации JSON-вывода для пачки {current_batch_number}...", log_file_handle)
                        is_valid_output = validate_batch_json_output(batch_json_content, EXPECTED_JSON_KEYS)

                        if not is_valid_output:
                            batch_error_description = "Вывод модели не соответствует ожидаемому JSON-формату (ошибки валидации)."
                            raise ValueError(batch_error_description)
                        
                        if batch_json_content.strip(): 
                            if needs_leading_comma_for_this_batch:
                                output_f.write(",\n") 
                            
                            output_f.write(batch_json_content)
                            output_f.flush() 

                            needs_leading_comma_for_this_batch = True
                        else:
                            log_message(f"Предупреждение: Модель вернула пустое или некорректное содержимое для пачки {current_batch_number}, но валидация прошла (что указывает на возможный пустой, но синтаксически корректный JSON). Пропускаем запись этой пачки в output.txt.", log_file_handle)

                        log_message(f"Пачка {current_batch_number} успешно обработана и добавлена в '{processing_output_file}'.", log_file_handle)
                        
                        next_start_line_index = i + BATCH_SIZE
                        write_checkpoint(next_start_line_index)
                        log_message(f"Прогресс сохранен: следующая пачка начнется с {next_start_line_index} строки.", log_file_handle)
                        
                        batch_processed_successfully = True 
                        successful_batches += 1
                        break 

                    except Exception as e:
                        retries += 1
                        batch_error_description = str(e).split('\n')[0] # Берем только первую строку ошибки
                        log_message(f"Ошибка при обработке/валидации пачки {current_batch_number} (попытка {retries}/{MAX_BATCH_RETRIES}): {batch_error_description}", log_file_handle)
                        if retries < MAX_BATCH_RETRIES:
                            log_message(f"Повторная попытка через {BATCH_RETRY_DELAY_SECONDS} секунд...", log_file_handle)
                            await asyncio.sleep(BATCH_RETRY_DELAY_SECONDS)
                        else:
                            log_message(f"\nВсе {MAX_BATCH_RETRIES} попыток для пачки {current_batch_number} провалились после валидации.", log_file_handle)
                            log_message(f"Обработка остановлена. При следующем запуске скрипт возобновит работу с этой пачки (строка {i}).", log_file_handle)
                            failed_batches += 1
                            break # Выход из цикла повторных попыток, чтобы не блокировать выполнение

                # Логирование результата каждой пачки
                start_line = i
                end_line = min(i + BATCH_SIZE, total_lines) - 1
                status = "УСПЕШНО" if batch_processed_successfully else "НЕУДАЧНО"
                log_message(f"Итог пачки {current_batch_number}: Строки {start_line}-{end_line}. Результат: {status}. Попыток: {retries + 1}. Ошибка: {batch_error_description if not batch_processed_successfully else 'Нет'}", log_file_handle)
                print()

                total_processed_batches += 1
                
                # Если пачка не была успешно обработана, но не все попытки исчерпаны,
                # или если все попытки исчерпаны, но это последняя пачка,
                # скрипт завершает работу в блоке except или после цикла.
                # Если произошел фатальный сбой, возвращаемся, не пытаясь закрыть output_f здесь.
                if not batch_processed_successfully and retries == MAX_BATCH_RETRIES:
                    return # Прерываем выполнение main, чтобы избежать записи закрывающей скобки

            # --- Шаг 6: Завершение ---
            # Запись закрывающей скобки ']' в конце всего процесса
            output_f.write("\n]\n") 
            log_message(f"\nВсего строк в Price.txt: {total_lines}", log_file_handle)
            log_message(f"Обработка завершена. Все результаты добавлены в файл '{processing_output_file}'.", log_file_handle)
            
            # Очищаем файл контрольной точки после полного успешного завершения обработки
            if os.path.exists(CHECKPOINT_FILE):
                os.remove(CHECKPOINT_FILE)
                log_message(f"Файл '{CHECKPOINT_FILE}' удален, так как обработка полностью завершена.", log_file_handle)

    finally:
        # Логирование общего итога и закрытие лог-файла
        if log_file_handle:
            log_message("\n--- Общий итог по обработке документа ---", log_file_handle)
            log_message(f"Всего обработано пачек: {total_processed_batches}", log_file_handle)
            log_message(f"Всего обработано строк: {min(i + BATCH_SIZE, total_lines) if 'i' in locals() else start_line_index}", log_file_handle)
            log_message(f"Успешно обработано пачек: {successful_batches}", log_file_handle)
            #log_message(f"Количество сбоев пачек (после всех попыток): {failed_batches}", log_file_handle)
            log_message(f"Общее количество попыток API-запросов: {total_api_requests}", log_file_handle)
            log_message("--- Конец лога ---", log_file_handle)
            log_file_handle.close()


# --- Точка входа для запуска скрипта ---
if __name__ == "__main__":
    asyncio.run(main())