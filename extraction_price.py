import pandas as pd
import re
import json
import os
import tkinter as tk
from tkinter import filedialog

# ==============================================================================
# ФУНКЦИИ ВВОДА-ВЫВОДА И СОХРАНЕНИЯ
# ==============================================================================

def select_input_file():
    """
    Открывает диалоговое окно для выбора входного файла (TXT или Excel).
    """
    root = tk.Tk()
    root.withdraw()
    
    file_path = filedialog.askopenfilename(
        title="Выберите исходный файл с номенклатурой (TXT или Excel)",
        filetypes=[("Текстовые файлы", "*.txt"), ("Файлы Excel", "*.xlsx *.xls"), ("Все файлы", "*.*")]
    )
    return file_path

def prepare_dataframe(data_list):
    """
    Преобразует список словарей в "плоский" DataFrame.
    """
    if not data_list: return None
    df = pd.DataFrame(data_list)
    # Проверяем наличие 'Технические характеристики' перед нормализацией
    if 'Технические характеристики' in df.columns:
        tech_specs_df = pd.json_normalize(df['Технические характеристики'])
        df = df.drop('Технические характеристики', axis=1)
        final_df = pd.concat([df, tech_specs_df], axis=1)
    else:
        final_df = df
    return final_df

def display_data_as_pandas_table(df):
    """
    Отображает готовый DataFrame в консоли.
    """
    if df is None: return
    pd.set_option('display.max_rows', 200); pd.set_option('display.max_columns', 30)
    pd.set_option('display.width', 120); pd.set_option('display.max_colwidth', 40)
    print("\n" + "="*50 + "\n--- ИТОГОВАЯ ТАБЛИЦА ДАННЫХ (ПРИМЕР) ---\n" + "="*50)
    print(df.head(20))
    print("\n" + "="*50 + "\n--- ИНФОРМАЦИЯ О ТАБЛИЦЕ ---\n" + "="*50)
    df.info(verbose=False, memory_usage="deep")

def save_to_excel(df, filename):
    """
    Сохраняет DataFrame в файл Excel с автоподбором ширины столбцов.
    """
    if df is None: return
    try:
        with pd.ExcelWriter(filename, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Номенклатура')
            worksheet = writer.sheets['Номенклатура']
            for column_cells in worksheet.columns:
                max_length = max((len(str(cell.value)) if cell.value is not None else 0) for cell in column_cells)
                worksheet.column_dimensions[column_cells[0].column_letter].width = max_length + 2
        print(f"✅ Данные успешно сохранены в Excel-файл: {filename}")
    except Exception as e: print(f"❌ Не удалось сохранить файл Excel. Ошибка: {e}")

def save_to_json(data_list, filename):
    """
    Сохраняет исходный список словарей в файл JSON.
    """
    if not data_list: return
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data_list, f, ensure_ascii=False, indent=4)
        print(f"✅ Данные успешно сохранены в JSON-файл: {filename}")
    except Exception as e: print(f"❌ Не удалось сохранить файл JSON. Ошибка: {e}")

# ==============================================================================
# ОСНОВНАЯ ФУНКЦИЯ ОБРАБОТКИ ДАННЫХ (КЛЮЧЕВЫЕ ИЗМЕНЕНИЯ ЗДЕСЬ)
# ==============================================================================

def process_file_data(file_path):
    """
    Читает и парсит данные из указанного TXT-файла.
    """
    try:
        # Определяем разделитель в зависимости от расширения файла
        _, file_extension = os.path.splitext(file_path)
        if file_extension.lower() == '.txt':
            # Читаем TXT-файл с разделителем табуляции
            df_raw = pd.read_csv(file_path, sep='\t', header=None, dtype=str)
        elif file_extension.lower() in ['.xlsx', '.xls']:
            # Ваш существующий код для Excel
            df_raw = pd.read_excel(file_path, header=None, dtype=str)
        else:
            print(f"Ошибка: Неподдерживаемый формат файла '{file_extension}'.")
            return []

        # Заменяем пустые значения (NaN) на пустые строки для единообразия
        df_raw = df_raw.fillna('')
        print("Данные из файла успешно загружены.")
    except Exception as e:
        print(f"Ошибка при чтении файла: {e}")
        return []

    processed_data = []
    
    # Ищем строку заголовка "код	артикул	Наименование	ед.изм.	Кол-во в уп.	Цена за ед. с НДС, руб.	Цена за ед. без НДС, руб."
    header_found = False
    header_row_index = -1
    for index, row in df_raw.iterrows():
        # Объединяем ячейки строки в одну строку текста для поиска заголовка
        line_as_string = '\t'.join(row.astype(str)) # Преобразуем в str на случай нестроковых типов данных
        if "код\tартикул\tНаименование\tед.изм.\tКол-во в уп.\tЦена за ед. с НДС, руб.\tЦена за ед. без НДС, руб." in line_as_string:
            header_row_index = index
            header_found = True
            break
            
    if not header_found:
        print("Ошибка: Строка заголовка 'код\tартикул\tНаименование...' не найдена в файле.")
        # Если заголовок не найден, пытаемся определить начало данных по первой строке, которая содержит "Кабеленесущие системы"
        category_found = False
        for index, row in df_raw.iterrows():
            line_as_string = '\t'.join(row.astype(str))
            if "Кабеленесущие системы" in line_as_string:
                header_row_index = index -1 # Устанавливаем индекс перед категорией
                category_found = True
                break
        if not category_found:
             print("Ошибка: Не удалось найти ни заголовок, ни начальную категорию 'Кабеленесущие системы'.")
             return []


    start_data_row = header_row_index + 1
    
    # Считываем фактические заголовки из найденной строки
    # В вашем файле заголовки: код, артикул, Наименование, ед.изм., Кол-во в уп., Цена за ед. с НДС, руб., Цена за ед. без НДС, руб.
    # Ваш текущий код использует больше полей, чем есть в файле.
    # Поэтому, будем использовать только те столбцы, что присутствуют в файле.
    # Согласно файлу:
    # 0: код
    # 1: артикул
    # 2: Наименование
    # 3: ед.изм.
    # 4: Кол-во в уп.
    # 5: Цена за ед. с НДС, руб.
    # 6: Цена за ед. без НДС, руб.

    # Итерируемся по строкам DataFrame, начиная с данных после заголовка
    # Пропускаем строки категорий, например "Кабеленесущие системы", "Кабельные лотки ЛНМЗТ/ЛПМЗТ", "Без перфорации"
    current_category = ""
    current_subcategory = ""

    for index, row in df_raw.iloc[start_data_row:].iterrows():
        parts = list(row.astype(str)) # Каждая строка - это уже готовый список "частей"
        
        # Проверка на пустую строку или строку с заголовком категории/подкатегории
        if not any(cell.strip() for cell in parts): # Если все ячейки в строке пустые
            continue

        # Проверяем, является ли строка заголовком категории или подкатегории
        # Если в первых двух столбцах есть что-то, а в остальных нет, это может быть категория
        if parts[0].strip() and not parts[1].strip() and not parts[2].strip():
            current_category = parts[0].strip()
            current_subcategory = "" # Сбрасываем подкатегорию при новой категории
            continue
        elif parts[0].strip() and parts[1].strip() and not parts[2].strip(): # Если есть 1 и 2, а 3 пустая, это подкатегория
            current_subcategory = parts[0].strip() if not parts[1].strip() else parts[1].strip() # Используем parts[0] если parts[1] пуста, иначе parts[1]
            if not parts[0].strip() and parts[1].strip(): # Если parts[0] пуста, но parts[1] не пуста
                current_subcategory = parts[1].strip()
            elif parts[0].strip() and not parts[1].strip(): # Если parts[0] не пуста, но parts[1] пуста
                current_subcategory = parts[0].strip()
            elif parts[0].strip() and parts[1].strip(): # Если и parts[0] и parts[1] не пустые, это может быть сложная категория
                if "лоток" in parts[1].lower(): # Пример логики для лотков
                    current_subcategory = parts[1].strip()
                else: # Предполагаем, что parts[0] является более общей категорией
                    current_category = parts[0].strip()
                    current_subcategory = parts[1].strip()
            continue
        elif not parts[0].strip() and parts[1].strip() and not parts[2].strip():
            current_subcategory = parts[1].strip()
            continue

        # Проверяем, является ли строка строкой данных (по наличию кода и наименования)
        # Убедимся, что строка не является пустой или нерелевантной строкой заголовка
        if not parts[0].strip() or not parts[2].strip(): # Если код или наименование отсутствуют, пропускаем
            continue

        try:
            # Обновленные индексы столбцов для вашего файла Price_to_json.txt
            # код	артикул	Наименование	ед.изм.	Кол-во в уп.	Цена за ед. с НДС, руб.	Цена за ед. без НДС, руб.
            item = {
                'Код товара': parts[0].strip(),
                'Артикул': parts[1].strip(),
                'Наименование товара': parts[2].strip(),
                'Единица измерения': parts[3].strip(),
                'Количество в упаковке': parts[4].strip(),
                'Цена за ед. с НДС, руб.': parts[5].strip(),
                'Цена за ед. без НДС, руб.': parts[6].strip(),
                'Категория': current_category,
                'Подкатегория': current_subcategory,
            }
            
            # В вашем файле нет явных столбцов для этих характеристик.
            # Если эти данные нужно извлекать из 'Наименование товара',
            # то логика их парсинга должна быть оставлена.
            # В данном примере, я убрал фиксированные индексы для этих полей,
            # так как их нет в файле Price_to_json.txt.
            tech_chars = {}
            
            nom_text = item['Наименование товара']
            
            # Извлечение "Размера"
            dim_match = re.search(r'(\d+(?:[.,]\d+)?)[хxХX-](\d+(?:[.,]\d+)?)(?:[хxХX-](\d+(?:[.,]\d+)?))?', nom_text)
            if dim_match:
                dims = [d.replace(',', '.') for d in dim_match.groups() if d]
                if dims: tech_chars["Размер"] = "x".join(dims)

            # Извлечение "Толщины"
            thick_match = re.search(r'толщ\.\s*([\d\.,]+)\s*мм', nom_text)
            if thick_match: tech_chars["Толщина"] = thick_match.group(1).replace(',', '.').strip()
            
            # Извлечение "Вид металла" и "Материал изделия"
            nom_text_lower = nom_text.lower()
            if "AISI 316" in nom_text: tech_chars["Вид металла"] = "Нержавеющая сталь AISI 316"
            elif "Н304" in nom_text: tech_chars["Вид металла"] = "Нержавеющая сталь AISI 304"
            elif "нержавеющая сталь" in nom_text_lower: tech_chars["Вид металла"] = "Нержавеющая сталь"
            elif "ГЦ" in nom_text: tech_chars["Вид металла"] = "Горячеоцинкованная сталь"
            elif "горячий цинк" in nom_text_lower: tech_chars["Вид металла"] = "Горячеоцинкованная сталь"
            elif "СЦ" in nom_text: tech_chars["Вид металла"] = "Сендзимир цинк"
            elif "оцинкованная" in nom_text_lower: tech_chars["Вид металла"] = "Сталь оцинкованная"
            
            if tech_chars.get("Вид металла") and "сталь" in tech_chars["Вид металла"].lower():
                tech_chars["Материал изделия"] = "Сталь"
            
            # Извлечение "класс прочности" для винтов
            strength_match = re.search(r'класс прочности ([\d\.]+)', nom_text)
            if strength_match:
                tech_chars["Класс прочности"] = strength_match.group(1)

            # Извлечение "покрытие"
            coating_match = re.search(r'гальван\.\s*цинк', nom_text)
            if coating_match:
                tech_chars["Покрытие"] = "Гальванический цинк"
            
            item['Технические характеристики'] = {k: v for k, v in tech_chars.items() if v}
            processed_data.append(item)
        except IndexError as ie:
            print(f"Ошибка индекса при обработке строки {index + 1}: {parts}. Возможно, не хватает столбцов в строке. Ошибка: {ie}")
            continue
        except Exception as ex:
            print(f"Ошибка при обработке строки {index + 1}: {parts} - {ex}")
            continue
            
    return processed_data

# ==============================================================================
# ГЛАВНАЯ ИСПОЛНЯЕМАЯ ЧАСТЬ
# ==============================================================================

def main():
    input_file = select_input_file()
    if not input_file:
        print("\nФайл не был выбран. Программа завершена.")
        return

    print(f"\nНачата обработка файла: {os.path.basename(input_file)}")
    final_catalog = process_file_data(input_file)
    
    if not final_catalog:
        print("\nДанные не были обработаны. Проверьте формат файла или ошибки выше.")
        return
        
    print(f"\nУспешно обработано позиций: {len(final_catalog)}")
    final_df = prepare_dataframe(final_catalog)
    display_data_as_pandas_table(final_df)
    
    base_filename = os.path.splitext(os.path.basename(input_file))[0]
    excel_output_filename = f"{base_filename}_обработанный.xlsx"
    json_output_filename = f"{base_filename}_обработанный.json"

    print("\n" + "="*50 + "\n--- СОХРАНЕНИЕ РЕЗУЛЬТАТОВ ---\n" + "="*50)
    save_to_excel(final_df, excel_output_filename)
    save_to_json(final_catalog, json_output_filename)
    
    print("\nПрограмма успешно завершила работу.")

if __name__ == "__main__":
    main()