import pandas as pd
import json
import os
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment, Font

def export_json_to_excel_with_formatting(filepath='output.txt', output_excel_path='output_formatted_table.xlsx'):
    """
    Загружает JSON-данные из указанного файла, преобразует их в таблицу Pandas
    и экспортирует в Excel файл.
    Автоматически масштабирует ширину колонок по содержимому, включает перенос текста,
    удаляет префикс "Технические характеристики." из названий колонок
    и добавляет объединенный заголовок "Технические характеристики" над соответствующими колонками.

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

        # --- Определение и переименование колонок "Технические характеристики" ---
        tech_specs_prefix = "Технические характеристики."
        # Находим все колонки, которые начинаются с префикса "Технические характеристики."
        tech_specs_cols_original = [col for col in df.columns if col.startswith(tech_specs_prefix)]
        
        # Если такие колонки найдены, определяем их диапазон и переименовываем
        if tech_specs_cols_original:
            # Получаем 0-based индекс первой колонки "Технические характеристики."
            first_tech_spec_col_idx_0_based = df.columns.get_loc(tech_specs_cols_original[0])
            
            # Определяем 1-based номера колонок Excel для объединения
            excel_start_col_for_tech_specs = first_tech_spec_col_idx_0_based + 1
            excel_end_col_for_tech_specs = df.shape[1] # Общее количество колонок в DataFrame

            # Создаем словарь для переименования: старое_имя -> новое_имя
            rename_mapping = {col: col.replace(tech_specs_prefix, "") for col in tech_specs_cols_original}
            df = df.rename(columns=rename_mapping)
            print(f"Колонки '{tech_specs_prefix}*' успешно переименованы.")
        else:
            excel_start_col_for_tech_specs = None # Нет колонок для объединения
            print(f"Предупреждение: Колонки с префиксом '{tech_specs_prefix}' не найдены.")


        # Создаем ExcelWriter с использованием движка openpyxl
        with pd.ExcelWriter(output_excel_path, engine='openpyxl') as writer:
            # Записываем DataFrame в лист Excel.
            # Начинаем запись со строки 2 (startrow=1), чтобы оставить место для нового заголовка в строке 1
            df.to_excel(writer, sheet_name='Данные Продукции', index=False, startrow=1)

            # Получаем активный лист Excel из объекта writer
            worksheet = writer.sheets['Данные Продукции']

            # --- Добавление и объединение заголовка "Технические характеристики" ---
            if excel_start_col_for_tech_specs is not None:
                start_col_letter = get_column_letter(excel_start_col_for_tech_specs)
                end_col_letter = get_column_letter(excel_end_col_for_tech_specs)
                
                # Объединяем ячейки в первой строке
                merge_range = f'{start_col_letter}1:{end_col_letter}1'
                worksheet.merge_cells(merge_range)
                
                # Записываем текст в объединенную ячейку (по адресу первой ячейки диапазона)
                merged_cell = worksheet.cell(row=1, column=excel_start_col_for_tech_specs)
                merged_cell.value = "Технические характеристики"
                
                # Применяем форматирование к объединенной ячейке
                merged_cell.alignment = Alignment(horizontal='center', vertical='center')
                merged_cell.font = Font(bold=True)
            
            # --- Автоматическое масштабирование ширины колонок ---
            # Теперь итерируемся по колонкам DataFrame (с уже переименованными названиями).
            for idx, col in enumerate(df.columns):
                column_letter = get_column_letter(idx + 1) # Преобразуем 0-based индекс в 1-based букву Excel

                max_length = len(str(col)) # Длина заголовка из DataFrame (уже переименованного)
                
                # Длина содержимого ячеек
                for cell_value in df[col].astype(str):
                    max_length = max(max_length, len(cell_value))
                
                adjusted_width = max_length * 1.1 
                if adjusted_width > 100: 
                    adjusted_width = 100
                worksheet.column_dimensions[column_letter].width = adjusted_width

            # --- Перенос текста внутри ячеек ---
            # Применяем стиль переноса текста ко всем ячейкам с данными (и заголовкам DataFrame).
            # Данные DataFrame и его заголовки теперь начинаются со строки 2.
            for row in worksheet.iter_rows(min_row=2, max_row=df.shape[0] + 1, # df.shape[0]+1 для учета заголовков
                                            min_col=1, max_col=df.shape[1]):
                for cell in row:
                    cell.alignment = Alignment(wrapText=True, vertical='top') 

        print(f"Таблица успешно экспортирована в '{output_excel_path}'.")
        print("Колонки автоматически масштабированы, текст внутри ячеек будет переноситься,")
        print("удален префикс 'Технические характеристики.' из названий колонок,")
        print("и добавлен объединенный заголовок 'Технические характеристики' над соответствующими колонками.")

    except json.JSONDecodeError as e:
        print(f"Ошибка: Файл '{filepath}' содержит некорректный JSON. Детали: {e}")
    except ImportError:
        print("Ошибка: Для экспорта в Excel необходима библиотека 'openpyxl'. Установите ее: pip install openpyxl")
    except Exception as e:
        print(f"Произошла непредвиденная ошибка при обработке файла '{filepath}': {e}")

if __name__ == "__main__":
    export_json_to_excel_with_formatting('output.txt', 'output_formatted_table.xlsx')