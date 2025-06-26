import google.generativeai as genai
import os
from dotenv import load_dotenv
import json
import re
import time
from google.api_core import exceptions # Импортируем для обработки исключений API

# --- 1. Настройка API-ключа ---
load_dotenv()

try:
    API_KEY = os.getenv('GEMINI_API_KEY')
    if not API_KEY:
        raise ValueError("API-ключ Gemini не найден в переменных окружения. Убедитесь, что он установлен как GEMINI_API_KEY в вашем .env файле.")
    genai.configure(api_key=API_KEY)
except Exception as e:
    print(f"Ошибка при получении API-ключа: {e}")
    print("Пожалуйста, убедитесь, что ваш ключ установлен как 'GEMINI_API_KEY' в файле '.env' в корневой папке проекта.")
    exit()

# --- 2. Функция для парсинга файла с товарными позициями ---
def parse_price_list(file_path):
    products = []
    try:
        # Попробуем открыть файл с кодировкой 'utf-16'
        with open(file_path, 'r', encoding='utf-16') as f:
            lines = f.readlines()
    except UnicodeDecodeError:
        print(f"Ошибка декодирования файла '{file_path}' с кодировкой 'utf-16'. Попытка с 'utf-8'...")
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
        except UnicodeDecodeError:
            print(f"Ошибка декодирования файла '{file_path}' с кодировкой 'utf-8'. Пожалуйста, проверьте кодировку файла.")
            return []
    except FileNotFoundError:
        print(f"Файл '{file_path}' не найден.")
        return []

    header_skipped = False
    line_num = 0
    for line in lines:
        line_num += 1
        stripped_line = line.strip()

        if not header_skipped:
            if "код" in stripped_line and "артикул" in stripped_line and "Наименование" in stripped_line:
                header_skipped = True
                # print(f"DEBUG: Пропущен заголовок на строке {line_num}: '{stripped_line}'") # Отладочное сообщение
            continue
        
        # Пропускаем строки категорий, которые не начинаются с 6 цифр, за которыми следует пробел
        # Используем '\s+' для одного или более пробельных символов
        if not re.match(r'^\d{6}\s+', stripped_line): 
            # print(f"DEBUG: Пропущена строка категории {line_num}: '{stripped_line}'") # Отладочное сообщение
            continue

        # Разделяем строку по табуляции, это более надежно для TSV файлов
        parts = stripped_line.split('\t')
        # print(f"DEBUG: Строка {line_num}: '{stripped_line}' -> Разделено на {len(parts)} частей: {parts}") # Отладочное сообщение

        if len(parts) >= 7: 
            try:
                # Очищаем строки цен, удаляя пробелы и заменяя запятые на точки
                # Проверяем, что индексы существуют перед доступом
                price_with_vat_str = parts[5].replace(' ', '').replace(',', '.') if len(parts) > 5 else ""
                price_without_vat_str = parts[6].replace(' ', '').replace(',', '.') if len(parts) > 6 else ""

                # Handle "По запросу" as price, более надежная проверка на число
                price_with_vat = float(price_with_vat_str) if price_with_vat_str and price_with_vat_str.replace('.', '', 1).isdigit() else "По запросу"
                price_without_vat = float(price_without_vat_str) if price_without_vat_str and price_without_vat_str.replace('.', '', 1).isdigit() else "По запросу"
                
                # Обработка "Кол-во в уп."
                qty_in_pack = parts[4].strip() if len(parts) > 4 else ""
                if qty_in_pack.isdigit():
                    qty_in_pack = int(qty_in_pack)
                else:
                    try: 
                        # Попробуем конвертировать в float, если это десятичное число
                        qty_in_pack = float(qty_in_pack.replace(',', '.'))
                    except ValueError:
                        pass # Оставляем как строку, если не число

                product = {
                    "Код": parts[0].strip(),
                    "Артикул": parts[1].strip(),
                    "Наименование": parts[2].strip(),
                    "Ед.изм.": parts[3].strip(),
                    "Кол-во в уп.": qty_in_pack,
                    "Цена за ед. с НДС, руб.": price_with_vat,
                    "Цена за ед. без НДС, руб.": price_without_vat
                }
                products.append(product)
                # print(f"DEBUG: Добавлен продукт: {product['Наименование']}") # Отладочное сообщение
            except (ValueError, IndexError) as e:
                print(f"DEBUG: Пропущена строка {line_num} из-за ошибки парсинга данных: '{stripped_line}' (Ошибка: {e})")
                print(f"DEBUG: Части: {parts}")
                continue
        else:
            print(f"DEBUG: Пропущена строка {line_num} из-за недостаточного количества частей ({len(parts)} < 7): '{stripped_line}'") # Отладочное сообщение
    return products

# --- 3. Функция для извлечения сущностей с помощью Gemini LLM (пакетная обработка) ---
def extract_entities_with_gemini_batch(product_names, model, max_retries=5, initial_delay=5):
    # Создаем один общий запрос для всех названий продуктов
    prompt = """
Извлеките следующие сущности из каждого названия продукта в списке и представьте их в формате JSON. Если сущность не найдена, используйте значение null.
Ваш ответ должен быть JSON-массивом, где каждый элемент массива - это JSON-объект, содержащий извлеченные сущности для соответствующего названия продукта из входного списка.

Список названий продуктов:
{product_names_json}

Сущности для извлечения:
- Размеры: Размеры продукта, если применимо (например, "50х50х3000", "М8х12"). Укажите размеры как строку.
- Толщина (mm): Толщина в мм, если указана.
- Материал: Материал изделия (например, "Сендзимир цинк", "гор. цинк", "сталь").
- Перфорация: Является ли продукт перфорированным (да/нет), если применимо.
- Радиус (mm): Радиус в мм, если применимо.
- Угол поворота: Градус поворота (например, "90 град.").

Пример JSON ответа (для двух продуктов):
[
    {{
        "Размеры": "100х50х3000",
        "Толщина (mm)": 0.55,
        "Материал": "Сендзимир цинк",
        "Перфорация": "да",
        "Радиус (mm)": null,
        "Угол поворота": null
    }},
    {{
        "Размеры": "М8х12",
        "Толщина (mm)": null,
        "Материал": "сталь",
        "Перфорация": "нет",
        "Радиус (mm)": null,
        "Угол поворота": null
    }}
]
""".format(product_names_json=json.dumps(product_names, ensure_ascii=False))
    
    for attempt in range(max_retries):
        try:
            response = model.generate_content(prompt)
            json_match = re.search(r'```json\s*(\[.*?\])\s*```', response.text, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
                return json.loads(json_str)
            else:
                try:
                    return json.loads(response.text)
                except json.JSONDecodeError:
                    print(f"DEBUG: Ответ модели не содержит валидного JSON: {response.text}")
                    raise
        except exceptions.ResourceExhausted as e:
            delay = initial_delay * (2 ** attempt)
            print(f"Превышен лимит квоты для батча. Попытка {attempt + 1}/{max_retries}. Ожидание {delay:.2f} секунд... (Ошибка: {e})")
            time.sleep(delay)
        except json.JSONDecodeError as e:
            print(f"Ошибка декодирования JSON для батча: {e}")
            print(f"Ответ модели: {response.text}")
            return [{}] * len(product_names) # Возвращаем список пустых словарей, чтобы сохранить длину
        except Exception as e:
            print(f"Непредвиденная ошибка при извлечении сущностей для батча: {e}")
            return [{}] * len(product_names) # Возвращаем список пустых словарей

    print(f"Не удалось получить ответ для батча после {max_retries} попыток из-за ошибок квоты/лимита.")
    return [{}] * len(product_names) # Возвращаем список пустых словарей в случае полной неудачи

# --- 4. Функция для сохранения результатов в JSON файл ---
def save_results(data, filename):
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        print(f"Промежуточные результаты сохранены в '{filename}'.")
    except Exception as e:
        print(f"Ошибка при сохранении результатов в файл '{filename}': {e}")

# --- 5. Основной процесс ---
if __name__ == "__main__":
    DATA_FILE = 'Price_to_json.txt'
    OUTPUT_JSON_FILE = 'products_with_extracted_entities.json'
    THROTTLE_DELAY = 6.0 # Задержка до 6.0 секунд (10 запросов/мин)
    BATCH_SIZE = 200 # Количество товаров для обработки за один API-запрос
    SAVE_INTERVAL = 1 # Сохранять результаты после каждого батча

    model = genai.GenerativeModel('gemini-2.5-flash')

    print(f"Загрузка данных из '{DATA_FILE}'...")
    products_data = parse_price_list(DATA_FILE)
    print(f"Загружено {len(products_data)} товарных позиций.")

    processed_products = []
    # Если файл с результатами уже существует, загрузим его, чтобы продолжить
    if os.path.exists(OUTPUT_JSON_FILE):
        try:
            with open(OUTPUT_JSON_FILE, 'r', encoding='utf-8') as f:
                processed_products = json.load(f)
            print(f"Загружено {len(processed_products)} ранее обработанных позиций из '{OUTPUT_JSON_FILE}'.")
        except json.JSONDecodeError:
            print(f"Ошибка декодирования существующего файла '{OUTPUT_JSON_FILE}'. Начнем с нуля.")
            processed_products = []
        except Exception as e:
            print(f"Ошибка при загрузке существующего файла '{OUTPUT_JSON_FILE}': {e}. Начнем с нуля.")
            processed_products = []

    # Определяем, с какой позиции начать обработку
    start_index = len(processed_products)
    
    if start_index > 0:
        if start_index <= len(products_data):
            last_processed_item_id = processed_products[-1].get("Код")
            current_data_item_id = products_data[start_index - 1].get("Код")
            if last_processed_item_id and current_data_item_id and last_processed_item_id != current_data_item_id:
                print(f"ВНИМАНИЕ: Последняя обработанная позиция (код: {last_processed_item_id}) в JSON-файле не соответствует позиции в исходных данных (код: {current_data_item_id}).")
                print("Рекомендуется проверить файлы или начать обработку с нуля, удалив products_with_extracted_entities.json.")
        elif start_index > len(products_data):
            print("ВНИМАНИЕ: Количество ранее обработанных позиций больше, чем общее количество в исходном файле.")
            print("Возможно, исходный файл был изменен или урезан. Начнем обработку с нуля.")
            processed_products = []
            start_index = 0

    for i in range(start_index, len(products_data), BATCH_SIZE):
        batch_products = products_data[i:i + BATCH_SIZE]
        batch_product_names = [product.get("Наименование", "") for product in batch_products]

        # Фильтруем пустые названия продуктов перед отправкой в LLM, но сохраняем их индексы
        valid_batch_names = []
        original_indices = []
        for idx, name in enumerate(batch_product_names):
            if name.strip():
                valid_batch_names.append(name)
                original_indices.append(idx)
            else:
                print(f"DEBUG: Пропущена позиция в батче из-за пустого наименования: '{name}' (индекс в батче: {idx})")
        
        extracted_entities_batch = [{}] * len(batch_product_names) # Инициализируем список для всех продуктов в батче

        if valid_batch_names:
            print(f"Обработка батча с {len(valid_batch_names)} продуктами (с {i+1} по {min(i + BATCH_SIZE, len(products_data))})")
            
            # Получаем извлеченные сущности только для валидных названий
            extracted_valid_entities = extract_entities_with_gemini_batch(valid_batch_names, model)
            
            # Распределяем полученные сущности обратно в extracted_entities_batch по оригинальным индексам
            for j, original_idx in enumerate(original_indices):
                if j < len(extracted_valid_entities):
                    extracted_entities_batch[original_idx] = extracted_valid_entities[j]

        # Объединяем извлеченные сущности с исходными данными продукта
        for j, product in enumerate(batch_products):
            product.update(extracted_entities_batch[j])
            processed_products.append(product)

        # Сохраняем результаты после каждого обработанного батча
        save_results(processed_products, OUTPUT_JSON_FILE)

        # Добавляем задержку после каждого запроса к API
        time.sleep(THROTTLE_DELAY)

    print("Задача завершена. Создан файл 'products_with_extracted_entities.json'.")