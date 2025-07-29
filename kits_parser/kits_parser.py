import pandas as pd
import json
import ast # Импортируем модуль ast

def convert_xlsx_to_json(xlsx_file_path, json_file_path, sheet_name=0):
    try:
        df = pd.read_excel(xlsx_file_path, sheet_name=sheet_name)

        # Преобразуем DataFrame в список словарей
        data_json = df.to_dict(orient='records')

        # Обрабатываем поле 'Комплектация' для каждого элемента
        for item in data_json:
            if 'Комплектация' in item and isinstance(item['Комплектация'], str):
                try:
                    # Используем ast.literal_eval для безопасного преобразования строки в кортеж
                    item['Комплектация'] = ast.literal_eval(item['Комплектация'])
                except (ValueError, SyntaxError) as e:
                    print(f"Предупреждение: Не удалось преобразовать 'Комплектация' для элемента {item.get('Код', 'Неизвестный код')}: {item['Комплектация']} - {e}")
                    # Оставляем как есть или обрабатываем ошибку по желанию

        with open(json_file_path, 'w', encoding='utf-8') as f:
            json.dump(data_json, f, ensure_ascii=False, indent=4)

        print(f"Файл '{xlsx_file_path}' успешно преобразован в '{json_file_path}'")

    except FileNotFoundError:
        print(f"Ошибка: Файл '{xlsx_file_path}' не найден.")
    except ValueError as e:
        print(f"Ошибка чтения файла XLSX: {e}. Возможно, неверное имя листа или формат файла.")
    except Exception as e:
        print(f"Произошла непредвиденная ошибка: {e}")

# --- Использование функции ---

if __name__ == "__main__":
    input_xlsx = "kits.xlsx"  # Укажите путь к вашему XLSX файлу
    output_json = "kits.json"
    convert_xlsx_to_json(input_xlsx, output_json)