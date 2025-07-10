import asyncio
import os
from gemini_processor_batch import GeminiTextProcessor

# Определение файла контрольной точки для сохранения прогресса
CHECKPOINT_FILE = 'progress.txt'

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
    
    # --- Управление открывающей скобкой и флагом для запятых ---
    if start_line_index == 0:
        # Если начинаем с нуля, очищаем output.txt и записываем открывающую скобку '['
        print(f"Начинаем новую обработку. Очистка файла '{processing_output_file}' и запись открывающей скобки '['...")
        with open(processing_output_file, 'w', encoding='utf-8') as f:
            f.write("[\n") 
        # Если начинаем с нуля, первый фрагмент JSON не требует ведущей запятой
        needs_leading_comma_for_this_batch = False
    else:
        # Если возобновляем, output.txt уже должен содержать открывающую скобку и часть данных.
        # Первая пачка после возобновления должна начинаться с запятой.
        print(f"Возобновление обработки с {start_line_index} строки ({start_line_index // BATCH_SIZE + 1}-я пачка).")
        needs_leading_comma_for_this_batch = True

    # --- Шаг 4: Инициализация обработчика Gemini ---
    print("\nИнициализация обработчика Gemini...")
    factual_config = {
        "temperature": 0.3,
    }
    processor = GeminiTextProcessor(generation_config=factual_config)
    
    # --- Шаг 5: Обработка файла пачками ---
    current_batch_number = start_line_index // BATCH_SIZE + 1 
    
    # Открываем файл output.txt один раз в режиме добавления для всего процесса обработки пачек
    with open(processing_output_file, 'a', encoding='utf-8') as output_f:
        for i in range(start_line_index, total_lines, BATCH_SIZE):
            positions_to_process = lines[i : i + BATCH_SIZE]
            
            if not positions_to_process:
                print(f"Предупреждение: Пачка, начинающаяся с {i} строки, пуста. Пропускаем.")
                continue 

            print(f"\nОбработка пачки {current_batch_number} (строки {i} - {min(i + BATCH_SIZE, total_lines) - 1} из {total_lines})...")
            
            # Подготовка файла input.txt для текущей пачки
            try:
                # Записываем в input.txt в стандартной кодировке UTF-8, это временный файл
                with open(processing_input_file, 'w', encoding='utf-8') as f:
                    f.writelines(positions_to_process)
                # print(f"Файл '{processing_input_file}' для пачки {current_batch_number} успешно создан/обновлен.")
            except IOError as e:
                print(f"Ошибка при записи во временный файл '{processing_input_file}' для пачки {current_batch_number}: {e}")
                # Останавливаем выполнение
                return 

            # Запуск обработчика Gemini для текущей пачки
            try:
                print(f"Отправка данных из '{processing_input_file}' на анализ. Ожидайте...")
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
                
            except Exception as e:
                print(f"\nКритическая ошибка при обработке пачки {current_batch_number} (строки {i}-{min(i + BATCH_SIZE, total_lines) - 1}): {e}")
                print(f"Обработка остановлена. При следующем запуске скрипт возобновит работу с этой пачки (строка {i}).")
                # Файл output_f будет закрыт автоматически при выходе из блока 'with'
                return 

            current_batch_number += 1

    # --- Шаг 6: Завершение ---
    # Запись закрывающей скобки ']' в конце всего процесса
    output_f.write("\n]\n") # Записываем закрывающую скобку и перевод строки.
    # Файл output_f будет автоматически закрыт при выходе из блока 'with'

    print(f"\nВсего строк в Price.txt: {total_lines}")
    print(f"Обработка завершена. Все результаты добавлены в файл '{processing_output_file}'.")
    
    # Очищаем файл контрольной точки после полного успешного завершения обработки
    if os.path.exists(CHECKPOINT_FILE):
        os.remove(CHECKPOINT_FILE)
        print(f"Файл '{CHECKPOINT_FILE}' удален, так как обработка полностью завершена.")


# --- Точка входа для запуска скрипта ---
if __name__ == "__main__":
    asyncio.run(main())