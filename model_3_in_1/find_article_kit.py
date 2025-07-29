import json

def load_output_data(output_file_path):
    """
    Загружает данные из output.json и создает словарь для быстрого поиска наименований по артикулу.
    """
    article_to_name_map = {}
    try:
        with open(output_file_path, 'r', encoding='utf-8') as f:
            output_data = json.load(f)
        for item in output_data:
            if "артикул товара" in item and "наименование товара" in item:
                article_to_name_map[item["артикул товара"]] = item["наименование товара"]
    except FileNotFoundError:
        print(f"Ошибка: Файл '{output_file_path}' не найден. Наименования из него не будут добавлены.")
    except json.JSONDecodeError:
        print(f"Ошибка: Не удалось прочитать JSON-файл '{output_file_path}'. Проверьте его формат.")
    except Exception as e:
        print(f"Произошла ошибка при загрузке или обработке '{output_file_path}': {e}")
    return article_to_name_map

def process_kit_by_article(kits_json_file_path, output_json_file_path, target_article):
    """
    Находит элемент по Артикулу в kits.json и выводит содержимое его "Комплектации",
    включая порядковый номер каждого компонента и соответствующее наименование из output.json.
    Также выводит "Наименование" основного изделия из kits.json.

    Args:
        kits_json_file_path (str): Путь к файлу kits.json.
        output_json_file_path (str): Путь к файлу output.json.
        target_article (str): Артикул, который нужно найти в kits.json.
    """
    # Загружаем данные из output.json для сопоставления наименований
    article_names = load_output_data(output_json_file_path)

    try:
        with open(kits_json_file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Ошибка: Файл '{kits_json_file_path}' не найден.")
        return
    except json.JSONDecodeError:
        print(f"Ошибка: Не удалось прочитать JSON-файл '{kits_json_file_path}'. Проверьте его формат.")
        return
    except Exception as e:
        print(f"Произошла ошибка при загрузке или обработке '{kits_json_file_path}': {e}")
        return

    found_item = None
    for item in data:
        if item.get('Артикул') == target_article:
            found_item = item
            break

    if found_item:
        print(f"\nВ базе комплектов найден элемент с Артикулом: '{target_article}'")
        
        # Получаем и выводим Наименование из найденного элемента kits.json
        main_item_name = found_item.get('Наименование', 'Наименование не найдено')
        print(f"Наименование изделия: {main_item_name}\n") # Вывод наименование изделия
        
        print("--- Комплектация ---\n")
        
        if 'Комплектация' in found_item and found_item['Комплектация']:
            for i, component in enumerate(found_item['Комплектация']):
                if isinstance(component, list) and len(component) == 2:
                    component_article = component[0]
                    quantity = component[1]
                    
                    # Получаем наименование из словаря
                    component_name = article_names.get(component_article, "Наименование не найдено")
                    
                    # Выводим в требуемом формате
                    print(f"Артикул комплекта {i + 1}: {component_article}")
                    print(f"Наименование {i + 1}: {component_name}")
                    print(f"Количество: {quantity}\n")
                else:
                    print(f"Предупреждение: Некорректный формат элемента комплектации: {component}\n")
        else:
            print("Графа 'Комплектация' отсутствует или пуста для данного элемента.\n")
    else:
        print(f"Элемент с Артикулом '{target_article}' не найден в базе комплектов.\n")

# --- Пример использования скрипта ---
if __name__ == "__main__":
    kits_file = "kits.json"       # Укажите путь к вашему kits.json файлу
    output_file = "output.json"   # Укажите путь к вашему output.json файлу

    # Запрашиваем Артикул у пользователя
    article_to_find = input("Введите Артикул для поиска: ")

    process_kit_by_article(kits_file, output_file, article_to_find)

    # Примеры использования с конкретными артикулами (можно раскомментировать для теста)
    # process_kit_by_article(kits_file, output_file, "ЛНМЗТ-50х50х3000-0,55-СЦ")