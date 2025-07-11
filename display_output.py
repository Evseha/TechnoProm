import pandas as pd
import json
import os
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment, Font, Border, Side

def export_json_to_excel_with_formatting(filepath='output.txt', output_excel_path='output_formatted_table.xlsx'):
    """
    Загружает JSON-данные из указанного файла, преобразует их в таблицу Pandas
    и экспортирует в Excel файл.
    Автоматически масштабирует ширину колонок по содержимому, включает перенос текста
    Дополнительно:
    1. Расчерчивает таблицу (добавляет границы ко всем ячейкам с данными и заголовками DataFrame).
    2. Центрирует текст по горизонтали во всех столбцах, начиная с четвертого.
    3. Устанавливает одинаковую высоту для всех строк таблицы с данными и заголовками DataFrame.

    Args:
        filepath (str): Путь к файлу JSON для загрузки.
        output_excel_path (str): Путь к файлу Excel, куда будут сохранены данные.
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

        # Создаем ExcelWriter с использованием движка openpyxl
        with pd.ExcelWriter(output_excel_path, engine='openpyxl') as writer:
            # Записываем DataFrame в лист Excel.
            # Начинаем запись со строки 1 (startrow=0), так как объединенный заголовок удален.
            df.to_excel(writer, sheet_name='Данные Продукции', index=False, startrow=0)

            # Получаем активный лист Excel из объекта writer
            worksheet = writer.sheets['Данные Продукции']

            # --- Автоматическое масштабирование ширины колонок ---
            for idx, col in enumerate(df.columns):
                column_letter = get_column_letter(idx + 1) # Преобразуем 0-based индекс в 1-based букву Excel

                max_length = len(str(col)) # Длина заголовка из DataFrame
                
                # Длина содержимого ячеек
                for cell_value in df[col].astype(str):
                    max_length = max(max_length, len(cell_value))
                
                adjusted_width = max_length * 1.1 
                if adjusted_width > 100: 
                    adjusted_width = 100
                worksheet.column_dimensions[column_letter].width = adjusted_width

            # --- Установка одинаковой высоты для всех строк с данными и заголовками ---
            fixed_row_height = 40 

            # Правильный диапазон: от строки 1 (заголовки DataFrame) до последней строки данных (строка 1 + df.shape[0])
            for row_num in range(1, df.shape[0] + 2): # Изменено: от 1 до df.shape[0] + 2
                worksheet.row_dimensions[row_num].height = fixed_row_height

            # --- Применение форматирования к ячейкам (границы, перенос текста, выравнивание) ---
            thin_border = Border(left=Side(style='thin'), 
                                 right=Side(style='thin'), 
                                 top=Side(style='thin'), 
                                 bottom=Side(style='thin'))

            # Правильный диапазон: от строки 1 (заголовки DataFrame) до последней строки данных (строка 1 + df.shape[0])
            for row_num in range(1, df.shape[0] + 2): # Изменено: от 1 до df.shape[0] + 2
                for col_num in range(1, df.shape[1] + 1):
                    cell = worksheet.cell(row=row_num, column=col_num)
                    
                    cell.border = thin_border

                    cell_alignment = Alignment(wrapText=True, vertical='top')
                    
                    # Логика центрирования для колонок начиная с четвертой остается
                    if col_num >= 4:
                        cell_alignment.horizontal = 'center'
                    else:
                        cell_alignment.horizontal = 'left'

                    cell.alignment = cell_alignment

        print(f"Таблица успешно экспортирована в '{output_excel_path}'.")

    except json.JSONDecodeError as e:
        print(f"Ошибка: Файл '{filepath}' содержит некорректный JSON. Детали: {e}")
    except ImportError:
        print("Ошибка: Для экспорта в Excel необходима библиотека 'openpyxl'. Установите ее: pip install openpyxl")
    except Exception as e:
        print(f"Произошла непредвиденная ошибка при обработке файла '{filepath}': {e}")

if __name__ == "__main__":
    export_json_to_excel_with_formatting('output.txt', 'output_formatted_table.xlsx')