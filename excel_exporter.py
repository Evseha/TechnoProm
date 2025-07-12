import pandas as pd
import json
import os
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment, Font, Border, Side

class ExcelExporter:
    """
    Класс для обработки JSON-файла, создания DataFrame и экспорта его в Excel.
    """
    def export_dataframe_to_excel(self, filepath: str, output_excel_path: str):
        """
        Загружает JSON-данные из указанного файла, преобразует их в таблицу Pandas
        и экспортирует в Excel файл.
        Автоматически масштабирует ширину колонок по содержимому, включает перенос текста
        Дополнительно:
        1. Расчерчивает таблицу (добавляет границы ко всем ячейкам с данными и заголовками DataFrame).
        2. Центрирует текст по горизонтали во всех столбцах, начиная с четвертого.
        3. Устанавливает одинаковую высоту для всех строк таблицы с данными и заголовками DataFrame.

        Args:
            filepath (str): Путь к файлу JSON для загрузки (например, 'output.txt').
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
                print(f"Ошибка: Содержимое файла '{filepath}' не является JSON-списком.")
                return

            if not data:
                print(f"Предупреждение: Файл '{filepath}' содержит пустой JSON-список. Excel файл не будет создан.")
                return

            # Преобразуем список словарей в DataFrame
            df = pd.DataFrame(data)

            # Записываем DataFrame в Excel
            # Убедитесь, что у вас установлен 'openpyxl': pip install openpyxl
            writer = pd.ExcelWriter(output_excel_path, engine='openpyxl')
            df.to_excel(writer, index=False, sheet_name='Data')

            workbook = writer.book
            worksheet = writer.sheets['Data']

            # Настройка ширины колонок
            for i, col in enumerate(df.columns):
                max_length = 0
                column = df[col]
                for cell in column:
                    try:
                        if len(str(cell)) > max_length:
                            max_length = len(str(cell))
                    except TypeError:
                        pass # Обработка NaN или других нестроковых типов
                adjusted_width = (max_length + 2) * 1.2 # Добавляем запас
                # Ограничиваем максимальную ширину, чтобы избежать слишком широких колонок
                if adjusted_width > 100:
                    adjusted_width = 100
                elif adjusted_width < 10:
                    adjusted_width = 10 # Минимальная ширина

                worksheet.column_dimensions[get_column_letter(i+1)].width = adjusted_width

            # Установка одинаковой высоты для всех строк (например, 20)
            for row_num in range(1, df.shape[0] + 2): # Включая строку заголовков
                worksheet.row_dimensions[row_num].height = 20

            # Применение стилей и форматирования
            header_font = Font(bold=True)
            thin_border = Border(left=Side(style='thin'),
                                 right=Side(style='thin'),
                                 top=Side(style='thin'),
                                 bottom=Side(style='thin'))

            # Применяем к заголовкам
            for col_num in range(1, df.shape[1] + 1):
                header_cell = worksheet.cell(row=1, column=col_num)
                header_cell.font = header_font
                header_cell.border = thin_border
                header_cell.alignment = Alignment(wrapText=True, vertical='top', horizontal='center')

            # Применяем к данным
            for row_num in range(2, df.shape[0] + 2): # От второй строки (после заголовков)
                for col_num in range(1, df.shape[1] + 1):
                    cell = worksheet.cell(row=row_num, column=col_num)
                    cell.border = thin_border

                    cell_alignment = Alignment(wrapText=True, vertical='top')
                    
                    # Логика центрирования для колонок начиная с четвертой
                    if col_num >= 4:
                        cell_alignment.horizontal = 'center'
                    else:
                        cell_alignment.horizontal = 'left'

                    cell.alignment = cell_alignment

            writer.close() # Важно закрыть writer для сохранения файла

            print(f"Таблица успешно экспортирована в '{output_excel_path}'.")

        except json.JSONDecodeError as e:
            print(f"Ошибка: Файл '{filepath}' содержит некорректный JSON. Детали: {e}")
        except ImportError:
            print("Ошибка: Для экспорта в Excel необходима библиотека 'openpyxl'. Установите ее: pip install openpyxl pandas")
        except Exception as e:
            print(f"Произошла непредвиденная ошибка при обработке файла '{filepath}': {e}")