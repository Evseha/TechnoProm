import pandas as pd
import json
import os
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment, Font, Border, Side

def export_json_to_excel_with_formatting(filepath='output.txt', output_excel_path='output_formatted_table.xlsx'):
    """
    Загружает JSON-данные из указанного файла, преобразует их в таблицу Pandas
    и экспортирует в Excel файл.
    Автоматически масштабирует ширину колонок по содержимому, включает перенос текста,
    удаляет префикс "Технические характеристики." из названий колонок
    и добавляет объединенный заголовок "Технические характеристики" над соответствующими колонками.
    Дополнительно:
    1. Расчерчивает таблицу (добавляет границы ко всем ячейкам с данными и заголовками DataFrame).
    2. Центрирует текст по горизонтали во всех столбцах, начиная с четвертого.
    3. Устанавливает одинаковую высоту для всех строк таблицы с данными и заголовками DataFrame.
    4. Исправлена проблема с форматированием последней строки.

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
            # Здесь по-прежнему предполагается, что все колонки до конца таблицы
            # являются "Техническими характеристиками" для цели объединенного заголовка.
            # Если это не так, excel_end_col_for_tech_specs нужно будет вычислить иначе.
            excel_end_col_for_tech_specs = df.shape[1] 

            # Создаем словарь для переименования: старое_имя -> новое_имя
            rename_mapping = {col: col.replace(tech_specs_prefix, "") for col in tech_specs_cols_original}
            df = df.rename(columns=rename_mapping)
            #print(f"Колонки '{tech_specs_prefix}*' успешно переименованы.")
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

            # Правильный диапазон: от строки 2 (заголовки DataFrame) до последней строки данных (строка 2 + df.shape[0])
            # Чтобы включить последнюю строку, верхний предел range должен быть на 1 больше
            for row_num in range(2, df.shape[0] + 3): # ИСПРАВЛЕНО: +3 вместо +2
                worksheet.row_dimensions[row_num].height = fixed_row_height

            # --- Применение форматирования к ячейкам (границы, перенос текста, выравнивание) ---
            thin_border = Border(left=Side(style='thin'), 
                                 right=Side(style='thin'), 
                                 top=Side(style='thin'), 
                                 bottom=Side(style='thin'))

            # Правильный диапазон: от строки 2 (заголовки DataFrame) до последней строки данных (строка 2 + df.shape[0])
            # Чтобы включить последнюю строку, верхний предел range должен быть на 1 больше
            for row_num in range(2, df.shape[0] + 3): # ИСПРАВЛЕНО: +3 вместо +2
                for col_num in range(1, df.shape[1] + 1):
                    cell = worksheet.cell(row=row_num, column=col_num)
                    
                    cell.border = thin_border

                    cell_alignment = Alignment(wrapText=True, vertical='top')
                    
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