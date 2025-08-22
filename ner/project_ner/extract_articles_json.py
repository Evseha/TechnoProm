import os
import json
from pathlib import Path
import spacy
from datetime import datetime

# --- ПАРАМЕТРЫ ---
INPUT_FOLDER = "./input_json"           # Папка с входными JSON
OUTPUT_FOLDER = "./output_json"         # Куда сохранять результаты
MODEL_NAME = "article_ner_model_zip/article_ner_model"  # Название твоей модели (должна быть установлена)
LOG_FILE = "./processing_log_json.txt"       # Файл с отчётом

# Создаём папки
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# --- Загрузка модели ---
print("Загрузка модели NER для артикулов...")
try:
    nlp = spacy.load(MODEL_NAME)
    print(f"✅ Модель '{MODEL_NAME}' успешно загружена.")
except OSError as e:
    raise RuntimeError(f"❌ Ошибка: модель '{MODEL_NAME}' не найдена. Убедись, что она установлена.\n{e}")
except Exception as e:
    raise RuntimeError(f"❌ Не удалось загрузить модель: {e}")

# --- Обработка одного JSON-файла ---
def process_json_file(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError as e:
            print(f"❌ Ошибка парсинга JSON в файле {file_path.name}: {e}")
            return None, 0, 0

    if not isinstance(data, list):
        print(f"❌ Формат данных в {file_path.name} не является списком. Пропущено.")
        return None, 0, 0

    processed_data = []
    articles_found = 0

    for item in data:
        # Извлекаем текст из поля "Номенклатура"
        text = item.get("Номенклатура", "").strip()
        if not text:
            item_copy = item.copy()
            item_copy["extracted_article"] = ""
            processed_data.append(item_copy)
            continue

        # Обработка текста моделью
        doc = nlp(text)

        # Ищем сущности с меткой ARTICLE (или какой ты использовал при обучении)
        article_candidates = [ent.text.strip() for ent in doc.ents if ent.label_ == "ARTICLE"]

        # Берём первый (основной) артикул — можно улучшить, если нужно несколько
        article = article_candidates[0] if article_candidates else ""

        # Копируем элемент и добавляем поле с артикулом
        item_copy = item.copy()
        item_copy["extracted_article"] = article

        processed_data.append(item_copy)

        if article:
            articles_found += 1

    return processed_data, len(data), articles_found

# --- Основная функция ---
def main():
    input_path = Path(INPUT_FOLDER)
    json_files = sorted(input_path.glob("*.json"))  # Сортируем для предсказуемости

    if not json_files:
        print(f"❌ В папке {INPUT_FOLDER} нет .json файлов.")
        return

    # Статистика
    total_files = 0
    total_rows = 0
    total_articles_found = 0

    print(f"🔍 Найдено {len(json_files)} JSON-файлов. Начинаем обработку...\n")

    with open(LOG_FILE, "w", encoding="utf-8") as log:
        log.write(f"=== ОТЧЁТ ПО ИЗВЛЕЧЕНИЮ АРТИКУЛОВ ===\n")
        log.write(f"Время начала: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        log.write(f"Модель: {MODEL_NAME}\n\n")

        for json_file in json_files:
            print(f"📄 Обработка: {json_file.name}")
            result_data, row_count, found_count = process_json_file(json_file)

            if result_data is None:
                log.write(f"[ПРОПУЩЕН] {json_file.name} — ошибка загрузки\n")
                continue

            # Сохраняем результат
            output_file = Path(OUTPUT_FOLDER) / f"processed_{json_file.name}"
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(result_data, f, ensure_ascii=False, indent=2)

            # Статистика
            total_files += 1
            total_rows += row_count
            total_articles_found += found_count

            # Логируем
            hit_rate = (found_count / row_count * 100) if row_count > 0 else 0
            log_entry = f"{json_file.name} | Строк: {row_count} | Артикулов: {found_count} | Успешность: {hit_rate:.1f}%\n"
            log.write(log_entry)
            print(f"✅ {log_entry.strip()}")

        # Итог
        summary = (
            f"\n📊 ИТОГИ:\n"
            f"Обработано файлов: {total_files}\n"
            f"Всего позиций: {total_rows}\n"
            f"Успешно извлечено артикулов: {total_articles_found}\n"
            f"Процент успешного извлечения: {total_articles_found / total_rows * 100:.1f}%\n"
            f"Время завершения: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        )
        log.write(summary)
        print(f"\n{summary}")

    print(f"✅ Готово! Результаты сохранены в папке: {OUTPUT_FOLDER}")
    print(f"📄 Детальный отчёт: {LOG_FILE}")

# --- Запуск ---
if __name__ == "__main__":
    main()