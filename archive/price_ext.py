import asyncio
import os
from gemini_processor import GeminiTextProcessor

async def main():
    """
    Основная функция-оркестратор:
    1. Читает первые 200 строк из Price.txt.
    2. Создает/очищает input.txt и записывает в него эти строки.
    3. Запускает обработку файла input.txt через GeminiTextProcessor.
    4. Результат сохраняется в output.txt.
    """
    
    # --- Шаг 1: Определение имен файлов ---
    price_source_file = 'Price.txt'
    processing_input_file = 'input.txt'
    processing_output_file = 'output.txt'

    print(f"Запуск скрипта-конвертера...")

    # --- Шаг 2: Чтение данных из Price.txt ---
    try:
        print(f"Чтение исходного файла '{price_source_file}'...")
        # ИСПРАВЛЕНИЕ: Используем 'utf-16' для чтения файла, созданного в Windows
        with open(price_source_file, 'r', encoding='utf-16') as f:
            lines = f.readlines()
        
        # Взятие первых N строк
        positions_to_process = lines[:60]
        
        if not positions_to_process:
            print("Ошибка: Исходный файл 'Price.txt' пуст. Обработка невозможна.")
            return

        print(f"Взято {len(positions_to_process)} позиций для обработки.")

    except FileNotFoundError:
        print(f"Ошибка: Файл '{price_source_file}' не найден в корневой папке. Пожалуйста, убедитесь, что он существует.")
        return
    except UnicodeError as e:
        print(f"Критическая ошибка кодировки при чтении файла '{price_source_file}': {e}")
        print("Файл может иметь кодировку, отличную от UTF-8 или UTF-16, или быть поврежден.")
        return

    # --- Шаг 3: Подготовка файла input.txt ---
    try:
        print(f"Подготовка файла '{processing_input_file}' для обработки...")
        # Записываем в input.txt в стандартной кодировке UTF-8, это правильно
        with open(processing_input_file, 'w', encoding='utf-8') as f:
            f.writelines(positions_to_process)
        print(f"Файл '{processing_input_file}' успешно создан/очищен и заполнен данными.")
    except IOError as e:
        print(f"Ошибка при записи в файл '{processing_input_file}': {e}")
        return

    # --- Шаг 4: Запуск обработчика Gemini ---
    print("\nИнициализация обработчика Gemini...")
    
    # Используем ту же конфигурацию, что и в main.py, для предсказуемых результатов
    factual_config = {
        "temperature": 0.3,
    }
    
    processor = GeminiTextProcessor(generation_config=factual_config)
    
    print(f"Отправка данных из '{processing_input_file}' на анализ. Ожидайте...")
    
    # Вызов основного асинхронного метода обработки
    await processor.process_text_from_file(processing_input_file, processing_output_file)
    
    print(f"\nОбработка успешно завершена. Результаты выгружены в файл '{processing_output_file}'.")


# --- Точка входа для запуска скрипта ---
if __name__ == "__main__":
    asyncio.run(main())