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
    Открывает диалоговое окно для выбора входного Excel-файла.
    """
    root = tk.Tk()
    root.withdraw()
    
    file_path = filedialog.askopenfilename(
        title="Выберите исходный Excel-файл с номенклатурой",
        filetypes=[("Файлы Excel", "*.xlsx *.xls"), ("Все файлы", "*.*")]
    )
    return file_path

def prepare_dataframe(data_list):
    """
    Преобразует список словарей в "плоский" DataFrame.
    """
    if not data_list: return None
    df = pd.DataFrame(data_list)
    tech_specs_df = pd.json_normalize(df['Технические характеристики'])
    df = df.drop('Технические характеристики', axis=1)
    final_df = pd.concat([df, tech_specs_df], axis=1)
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
                max_length = max(len(str(cell.value)) for cell in column_cells if cell.value)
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
    Читает и парсит данные из указанного Excel-файла.
    """
    try:
        # Читаем Excel-файл в DataFrame. 
        # header=None - чтобы pandas не пытался сам найти заголовок.
        # dtype=str - чтобы все данные (особенно коды с нулями) читались как текст.
        df_raw = pd.read_excel(file_path, header=None, dtype=str)
        # Заменяем пустые значения (NaN) на пустые строки для единообразия
        df_raw = df_raw.fillna('')
        print("Данные из Excel успешно загружены.")
    except Exception as e:
        print(f"Ошибка при чтении Excel-файла: {e}")
        return []

    # Ищем строку с заголовком, как и раньше, но теперь в DataFrame
    header_row_index = -1
    for index, row in df_raw.iterrows():
        # Объединяем ячейки строки в одну строку текста, чтобы найти в ней заголовок
        line_as_string = '\t'.join(row)
        if "Код\t\t\tАртикул\tНоменклатура" in line_as_string:
            header_row_index = index
            break
    
    if header_row_index == -1:
        print("Ошибка: Строка заголовка 'Код...Артикул...Номенклатура' не найдена в файле.")
        return []

    processed_data = []
    start_data_row = header_row_index + 1
    
    # Пропускаем строку "000 ф ф", если она есть
    if start_data_row < len(df_raw):
        first_data_row_str = '\t'.join(df_raw.iloc[start_data_row])
        if first_data_row_str.strip().startswith("000\t\t\tф\tф"):
            start_data_row += 1

    # Итерируемся по строкам DataFrame, начиная с данных после заголовка
    for index, row in df_raw.iloc[start_data_row:].iterrows():
        parts = list(row) # Каждая строка - это уже готовый список "частей"
        
        if len(parts) < 20: parts.extend([''] * (20 - len(parts)))
        
        try:
            item = {'Код товара': parts[0], 'Артикул': parts[3], 'Наименование товара': parts[4], 'Единица измерения': parts[6], 'Единица упаковки': parts[9], 'Количество в упаковке': parts[10], 'Объем упаковки': parts[11], 'ТН ВЭД Код': parts[16], 'Вид воспроизводства': parts[17], 'Ценовая группа': parts[18], 'Производитель': parts[19]}
            tech_chars = {'Материал изделия': parts[12], 'Размер': parts[13], 'Вид металла': parts[14], 'Толщина': parts[15], 'Вес': parts[7], 'Объем': parts[8]}
            
            nom_text = item['Наименование товара']
            if not tech_chars.get("Размер"):
                dim_match = re.search(r'(\d+(?:[.,]\d+)?)[хxХX-](\d+(?:[.,]\d+)?)(?:[хxХX-](\d+(?:[.,]\d+)?))?', nom_text)
                if dim_match:
                    dims = [d.replace(',', '.') for d in dim_match.groups() if d]
                    if dims: tech_chars["Размер"] = "x".join(dims)
            if not tech_chars.get("Толщина"):
                thick_match = re.search(r'\(\s*([\d\.,]+)\s*мм\s*\)', nom_text)
                if thick_match: tech_chars["Толщина"] = thick_match.group(1).replace(',', '.').strip()
            if not tech_chars.get("Вид металла"):
                nom_text_lower = nom_text.lower()
                if "AISI 316" in nom_text: tech_chars["Вид металла"] = "Нержавеющая сталь AISI 316"
                elif "Н304" in nom_text: tech_chars["Вид металла"] = "Нержавеющая сталь AISI 304"
                elif "нержавеющая сталь" in nom_text_lower: tech_chars["Вид металла"] = "Нержавеющая сталь"
                elif "ГЦ" in nom_text: tech_chars["Вид металла"] = "Горячеоцинкованная сталь"
                elif "горячий цинк" in nom_text_lower: tech_chars["Вид металла"] = "Горячеоцинкованная сталь"
                elif "СЦ" in nom_text: tech_chars["Вид металла"] = "Сендзимир цинк"
                elif "оцинкованная" in nom_text_lower: tech_chars["Вид металла"] = "Сталь оцинкованная"
            if not tech_chars.get("Материал изделия"):
                if tech_chars.get("Вид металла") and "сталь" in tech_chars["Вид металла"].lower():
                    tech_chars["Материал изделия"] = "Сталь"
            
            item['Технические характеристики'] = {k: v for k, v in tech_chars.items() if v}
            processed_data.append(item)
        except Exception as ex:
            print(f"Ошибка при обработке строки {index + 1}: {row.to_list()} - {ex}")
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