import pandas as pd
import json
import os

def inspect_dataframe_types(filepath='output.txt'):
    """
    Загружает JSON-данные из указанного файла, преобразует их в таблицу Pandas
    и выводит типы данных каждого столбца в консоль.

    Args:
        filepath (str): Путь к файлу JSON для загрузки.
    """
    if not os.path.exists(filepath):
        print(f"Ошибка: Файл '{filepath}' не найден. Убедитесь, что он существует и доступен.")
        return

    try:
        # Загружаем JSON из файла
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        if not isinstance(data, list):
            print(f"Ошибка: Ожидается, что корневой элемент JSON файла '{filepath}' будет списком объектов.")
            return

        # Преобразуем JSON в плоскую таблицу Pandas, разворачивая вложенные структуры
        df = pd.json_normalize(data)

        print(f"\nТипы данных столбцов в таблице Pandas, загруженной из '{filepath}':\n")
        print(df.dtypes)
        print("\n" + "="*60 + "\n")
        print()
        print(df.iloc[8,4])
        print(type(df.iloc[8,4]))

    except json.JSONDecodeError as e:
        print(f"Ошибка: Файл '{filepath}' содержит некорректный JSON. Детали: {e}")
    except Exception as e:
        print(f"Произошла непредвиденная ошибка при обработке файла '{filepath}': {e}")

if __name__ == "__main__":
    inspect_dataframe_types('output.txt')