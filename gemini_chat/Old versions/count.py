import json

try:
    with open('products_with_extracted_entities.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    if isinstance(data, list):
        count = len(data)
        print(f"Файл содержит {count} отдельных словарей.")
    else:
        print("Содержимое файла не является списком.")
except FileNotFoundError:
    print("Файл 'products_with_extracted_entities.json' не найден.")
except json.JSONDecodeError:
    print("Ошибка декодирования JSON. Убедитесь, что файл является валидным JSON.")
except Exception as e:
    print(f"Произошла ошибка: {e}")