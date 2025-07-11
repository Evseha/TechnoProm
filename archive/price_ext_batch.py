import asyncio
import os
from gemini_processor_batch import GeminiTextProcessor

# Определение файла контрольной точки для сохранения прогресса
CHECKPOINT_FILE = 'progress.txt'

# Параметры для повторных попыток обработки пачки
MAX_BATCH_RETRIES = 5 # Максимальное количество попыток обработки одной пачки
BATCH_RETRY_DELAY_SECONDS = 60 # Задержка между повторными попытками в секундах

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
    BATCH_SIZE = 60 # Количество строк в одной пачке для обработки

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

    # --- Шаг 4: Инициализация обработчика Gemini ---
    print("\nИнициализация обработчика Gemini...")
    factual_config = {
        "temperature": 0.3,
    }
    # Изначально инициализируем процессор один раз
    # processor = GeminiTextProcessor(generation_config=factual_config) # Эта строка будет перемещена внутрь цикла for/while


    # --- Шаг 5: Обработка файла пачками ---
    current_batch_number = start_line_index // BATCH_SIZE + 1 
    
    # Открываем файл output.txt один раз в режиме добавления для всего процесса обработки пачек
    # Файл output_f будет открыт на протяжении всего цикла обработки пачек
    with open(processing_output_file, 'a', encoding='utf-8') as output_f:
        for i in range(start_line_index, total_lines, BATCH_SIZE):
            positions_to_process = lines[i : i + BATCH_SIZE]
            
            # Пункт 1: Корректная обработка пачек с количеством позиций менее BATCH_SIZE.
            # Это уже обрабатывается срезом [i : i + BATCH_SIZE],
            # который автоматически берет оставшиеся элементы.
            # Если пачка пуста (например, если i >= total_lines), пропускаем.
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
                    if retries > 0: # Пересоздаем только если это повторная попытка
                        print(f"Переинициализация GeminiTextProcessor для попытки {retries + 1}...")
                    
                    # Инициализируем процессор внутри цикла повторных попыток
                    processor = GeminiTextProcessor(generation_config=factual_config)
                    
                    # Подготовка файла input.txt для текущей пачки
                    # Записываем в input.txt в стандартной кодировке UTF-8, это временный файл
                    with open(processing_input_file, 'w', encoding='utf-8') as f:
                        f.writelines(positions_to_process)
                    
                    print(f"Отправка данных из '{processing_input_file}' на анализ. Попытка {retries + 1}/{MAX_BATCH_RETRIES}. Ожидайте...")
                    
                    # GeminiTextProcessor теперь возвращает содержимое JSON-массива (без внешних [])
                    batch_json_content = await processor.process_text_from_file(processing_input_file)
                    
                    # --- Запись JSON-содержимого с учетом запятых ---
                    # Проверяем, есть ли что записывать от модели
                    if batch_json_content.strip(): 
                        if needs_leading_comma_for_this_batch:
                            output_f.write(",\n") # Добавляем запятую перед новым фрагментом JSON
                        
                        output_f.write(batch_json_content)
                        output_f.flush() # Принудительная запись данных на диск

                        # После успешной записи первого фрагмента, все последующие будут нуждаться в запятой
                        needs_leading_comma_for_this_batch = True
                    else:
                        print(f"Предупреждение: Модель вернула пустое или некорректное содержимое для пачки {current_batch_number}. Пропускаем запись этой пачки в output.txt.")

                    print(f"Пачка {current_batch_number} успешно обработана и добавлена в '{processing_output_file}'.")
                    
                    # Сохранение контрольной точки после успешной обработки пачки
                    next_start_line_index = i + BATCH_SIZE
                    write_checkpoint(next_start_line_index)
                    print(f"Прогресс сохранен: следующая пачка начнется с {next_start_line_index} строки.")
                    
                    batch_processed_successfully = True # Устанавливаем флаг успешного выполнения
                    break # Выход из цикла повторных попыток, если пачка успешно обработана

                except Exception as e:
                    retries += 1
                    print(f"Ошибка при обработке пачки {current_batch_number} (попытка {retries}/{MAX_BATCH_RETRIES}): {e}")
                    if retries < MAX_BATCH_RETRIES:
                        print(f"Повторная попытка через {BATCH_RETRY_DELAY_SECONDS} секунд...")
                        await asyncio.sleep(BATCH_RETRY_DELAY_SECONDS)
                    else:
                        print(f"\nВсе {MAX_BATCH_RETRIES} попыток для пачки {current_batch_number} провалились.")
                        print(f"Обработка остановлена. При следующем запуске скрипт возобновит работу с этой пачки (строка {i}).")
                        # Если все попытки для пачки неудачны, возвращаемся из main().
                        # Файл output_f будет корректно закрыт при выходе из with-блока.
                        return 

            current_batch_number += 1

        # --- Шаг 6: Завершение ---
        # Запись закрывающей скобки ']' в конце всего процесса
        # Эта строка находится внутри блока 'with open(...) as output_f:', 
        # поэтому output_f гарантированно открыт.
        output_f.write("\n]\n") 

    # После выхода из with-блока, output_f автоматически закрывается.

    print(f"\nВсего строк в Price.txt: {total_lines}")
    print(f"Обработка завершена. Все результаты добавлены в файл '{processing_output_file}'.")
    
    # Очищаем файл контрольной точки после полного успешного завершения обработки
    if os.path.exists(CHECKPOINT_FILE):
        os.remove(CHECKPOINT_FILE)
        print(f"Файл '{CHECKPOINT_FILE}' удален, так как обработка полностью завершена.")


# --- Точка входа для запуска скрипта ---
if __name__ == "__main__":
    asyncio.run(main())