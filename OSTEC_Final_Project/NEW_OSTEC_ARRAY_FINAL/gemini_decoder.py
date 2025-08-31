import os
import logging
from typing import Tuple
import google.generativeai as genai # type: ignore
import PyPDF2  # type: ignore
import pdfplumber  # type: ignore


class GeminiDecoder:
    """Класс для декодирования текста с помощью Gemini API с поддержкой просмотра PDF"""
    
    def __init__(self):
        self.model = None
        self.api_key = None
        self.page_rotations = {}  # Для хранения поворотов страниц
    
    def _initialize_api(self, api_key: str) -> bool:
        """Инициализация Gemini API с переданным ключом"""
        try:
            if not api_key:
                logging.error("API ключ не предоставлен")
                return False
            
            self.api_key = api_key
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel(model_name="gemini-2.0-flash-exp")
            
            logging.info("Gemini API успешно инициализирован")
            return True
            
        except Exception as e:
            logging.error(f"Ошибка при инициализации Gemini API: {str(e)}")
            return False
    
    def test_connection(self, api_key: str = None) -> Tuple[bool, str]:
        """Тестирование соединения с Gemini API"""
        try:
            # Если передан API ключ, инициализируем API
            if api_key:
                success = self._initialize_api(api_key)
                if not success:
                    return False, "Не удалось инициализировать API с данным ключом"
            
            if not self.model:
                return False, "Модель не инициализирована. Введите корректный API ключ"
            
            test_prompt = "Напиши одно слово: 'работает'"
            response = self.model.generate_content(test_prompt)
            
            if response and response.text:
                return True, "✅ Соединение с Gemini API работает"
            else:
                return False, "❌ Нет ответа от Gemini API"
                
        except Exception as e:
            return False, f"❌ Ошибка соединения: {str(e)}"
    
    def _extract_text_from_pdf_pypdf2(self, file_path: str, page_numbers: list = None) -> Tuple[bool, str]:
        """Извлечение текста из PDF с помощью PyPDF2"""
        try:
            text = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                total_pages = len(pdf_reader.pages)
                
                # Если не указаны конкретные страницы, обрабатываем все
                if page_numbers is None:
                    pages_to_process = range(total_pages)
                else:
                    # Конвертируем номера страниц (с 1) в индексы (с 0)
                    pages_to_process = [p-1 for p in page_numbers if 1 <= p <= total_pages]
                
                for page_num in pages_to_process:
                    page = pdf_reader.pages[page_num]
                    page_text = page.extract_text()
                    if page_text:
                        text += f"\n--- Страница {page_num + 1} ---\n"
                        text += page_text + "\n"
            
            if text.strip():
                return True, text
            else:
                return False, "Не удалось извлечь текст с PyPDF2"
                
        except Exception as e:
            return False, f"Ошибка PyPDF2: {str(e)}"
    
    def _extract_text_from_pdf_pdfplumber(self, file_path: str, page_numbers: list = None) -> Tuple[bool, str]:
        """Извлечение текста из PDF с помощью pdfplumber (лучше для таблиц) с учетом поворотов"""
        try:
            text = ""
            with pdfplumber.open(file_path) as pdf:
                total_pages = len(pdf.pages)
                
                # Если не указаны конкретные страницы, обрабатываем все
                if page_numbers is None:
                    pages_to_process = range(total_pages)
                else:
                    # Конвертируем номера страниц (с 1) в индексы (с 0)
                    pages_to_process = [p-1 for p in page_numbers if 1 <= p <= total_pages]
                
                for page_index in pages_to_process:
                    page = pdf.pages[page_index]
                    page_num = page_index + 1
                    
                    # Проверяем есть ли поворот для этой страницы
                    rotation_angle = self.page_rotations.get(page_num, 0)
                    if rotation_angle != 0:
                        # Применяем поворот к странице для корректного извлечения текста
                        page = page.rotate(rotation_angle)
                    
                    page_text = ""
                    
                    # Пытаемся извлечь как таблицу
                    tables = page.extract_tables()
                    if tables:
                        for table in tables:
                            for row in table:
                                if row:  # Проверяем что строка не пустая
                                    # Объединяем ячейки строки через табуляцию
                                    row_text = '\t'.join([str(cell) if cell else '' for cell in row])
                                    page_text += row_text + "\n"
                    else:
                        # Если таблиц нет, извлекаем как обычный текст
                        extracted_text = page.extract_text()
                        if extracted_text:
                            page_text += extracted_text + "\n"
                    
                    if page_text.strip():
                        rotation_info = f" (повернута на {rotation_angle}°)" if rotation_angle != 0 else ""
                        text += f"\n--- Страница {page_num}{rotation_info} ---\n"
                        text += page_text
            
            if text.strip():
                return True, text
            else:
                return False, "Не удалось извлечь текст с pdfplumber"
                
        except Exception as e:
            return False, f"Ошибка pdfplumber: {str(e)}"
    
    def read_file(self, file_path: str, page_numbers: list = None) -> Tuple[bool, str]:
        """Чтение PDF файла и извлечение текста с выбранных страниц"""
        try:
            # Проверяем что файл существует
            if not os.path.exists(file_path):
                return False, f"Файл не найден: {file_path}"
            
            # Проверяем что это PDF файл
            if not file_path.lower().endswith('.pdf'):
                return False, "Поддерживаются только PDF файлы"
            
            # Сначала пробуем pdfplumber (лучше для таблиц)
            print(f"Попытка извлечения текста с помощью pdfplumber со страниц: {page_numbers if page_numbers else 'все страницы'}...")
            success, content = self._extract_text_from_pdf_pdfplumber(file_path, page_numbers)
            
            if success and content.strip():
                print("Текст успешно извлечен с помощью pdfplumber")
                return True, content
            
            # Если pdfplumber не сработал, пробуем PyPDF2
            print(f"Попытка извлечения текста с помощью PyPDF2 со страниц: {page_numbers if page_numbers else 'все страницы'}...")
            success, content = self._extract_text_from_pdf_pypdf2(file_path, page_numbers)
            
            if success and content.strip():
                print("Текст успешно извлечен с помощью PyPDF2")
                return True, content
            
            return False, "Не удалось извлечь текст из PDF файла"
            
        except Exception as e:
            return False, f"Ошибка чтения PDF файла: {str(e)}"
    
    def extract_items_from_text(self, text_content: str) -> Tuple[bool, str]:
        """Извлечение изделий из текста с помощью Gemini"""
        try:
            if not self.model:
                return False, "Модель Gemini не инициализирована"
            
            prompt = (
                "Ты профессиональный специалист по извлечению данных из технических документов. "
                "Твоя задача — извлечь АБСОЛЮТНО ВСЕ товарные позиции из документа без исключений.\n\n"
                
                "ВАЖНО: Обрабатывай ВСЕ страницы документа полностью! Не останавливайся на первой странице!\n\n"
                
                "ТИПЫ ДОКУМЕНТОВ:\n"
                "1. ПРАЙС-ЛИСТЫ: строки вида '[АРТИКУЛ] [КОД] [НАИМЕНОВАНИЕ] [ЕДИНИЦА] [КОЛ-ВО] [ЦЕНЫ]'\n"
                "2. СПЕЦИФИКАЦИИ: табличный формат с колонками 'Позиция', 'Наименование', 'Код', 'Количество' и т.д.\n"
                "3. КАТАЛОГИ: любой другой формат с техническими изделиями\n\n"
                
                "ПРАВИЛА ОПРЕДЕЛЕНИЯ ТИПА ИЗДЕЛИЯ:\n"
                "- Код ШМ/ШМУ = ШАЙБА (даже если в тексте написано 'болт'!)\n"
                "- Код ШП = ШПИЛЬКА\n"
                "- Код Б/БМ = БОЛТ\n"
                "- Код В/ВМ = ВИНТ\n"
                "- По названию: 'Лоток' = ЛОТОК, 'Крышка' = КРЫШКА, 'Соединитель' = СОЕДИНИТЕЛЬ и т.д.\n\n"
                
                "АЛГОРИТМ РАБОТЫ:\n"
                "1. Определи тип документа (прайс-лист, спецификация или каталог)\n"
                "2. Просмотри ВЕСЬ документ от начала до конца\n"
                "3. Найди ВСЕ строки с товарными позициями\n"
                "4. Для ПРАЙС-ЛИСТОВ: ищи строки с числовым артикулом в начале\n"
                "5. Для СПЕЦИФИКАЦИЙ: ищи строки в таблице с позициями (игнорируй заголовки)\n"
                "6. Для каждой позиции извлеки:\n"
                "   - Правильный тип изделия\n"
                "   - Размеры/характеристики\n"
                "   - Стандарт и покрытие\n"
                "   - Код изделия\n"
                "   - Количество (из колонки 'Количество' или фразы '(в упаковке X шт)')\n\n"
                
                "ФОРМАТ ВЫВОДА:\n"
                "[ТИП] [РАЗМЕР], [СТАНДАРТ] [ХАРАКТЕРИСТИКИ], [КОД], [КОЛИЧЕСТВО] штук\n\n"
                
                "ПРИМЕРЫ ДЛЯ ПРАЙС-ЛИСТОВ:\n"
                "Шайба 10, ГОСТ 11371 гальван. цинк, ШМ-10-ГОСТ-ЭЦ, 100 штук\n"
                "Шпилька М6х2000, DIN 975 класс прочности 4.6 гальван. цинк, ШП-6х2000.46-DIN-ЭЦ, 25 штук\n\n"
                
                "ПРИМЕРЫ ДЛЯ СПЕЦИФИКАЦИЙ:\n"
                "Лоток 300х80х3000, толщ. 1,5 мм Сендзимир цинк, НЛО-300х80х3000-1,5-СЦ, 87 штук\n"
                "Винт М6х12, DIN 7985 класс прочности 4.8 гальван. цинк, ВМ-6х12.48-DIN-ЭЦ, 168 штук\n"
                "Соединитель лотковый универсальный, для лотка высотой 80 мм толщ. 1,0 мм, СЛУМ-80-1,0-СЦ, 32 штуки\n\n"
                
                "КРИТИЧЕСКИ ВАЖНО:\n"
                "- Обработай ВСЕ строки с товарами, включая последние на каждой странице\n"
                "- ВСЕГДА указывай количество из колонки 'Количество' в спецификациях\n"
                "- В спецификациях игнорируй строки-заголовки ('Лотки', 'Метизы', 'Подвесы' и т.д.)\n"
                "- Обрабатывай только строки с конкретными изделиями\n"
                "- Если количество не найдено, пиши 'нет данных'\n"
                "- Исправляй неправильные названия типов (ШМУ = шайба, не болт!)\n"
                "- Не пропускай ни одной позиции\n"
                "- Выводи только итоговые строки, без пояснений и заголовков\n\n"
                
                f"Текст для анализа:\n{text_content}"
            )
            
            response = self.model.generate_content(prompt)
            
            if response and response.text:
                result = response.text.strip()
                
                # Очищаем результат от возможных артефактов
                lines = result.split('\n')
                cleaned_lines = []
                
                for line in lines:
                    line = line.strip()
                    # Пропускаем пустые строки и строки с заголовками
                    if line and not line.startswith('#') and not line.startswith('**') and ',' in line:
                        # Убираем markdown форматирование если есть
                        line = line.replace('**', '').replace('*', '')
                        cleaned_lines.append(line)
                
                return True, '\n'.join(cleaned_lines)
            else:
                return False, "Пустой ответ от Gemini"
                
        except Exception as e:
            return False, f"Ошибка обработки: {str(e)}"
    
    def process_file(self, file_path: str, api_key: str = None, page_numbers: list = None, page_rotations: dict = None) -> Tuple[bool, str, str]:
        """Полная обработка PDF файла с выбранных страниц"""
        try:
            # Если передан API ключ, инициализируем API
            if api_key:
                success = self._initialize_api(api_key)
                if not success:
                    return False, "Не удалось инициализировать API", ""
            
            # Проверяем что модель инициализирована
            if not self.model:
                return False, "API не инициализирован. Введите корректный API ключ", ""
            
            # Сохраняем информацию о поворотах страниц если передана
            if page_rotations:
                self.page_rotations = page_rotations
            
            success, content = self.read_file(file_path, page_numbers)
            if not success:
                return False, content, ""
            
            success, result = self.extract_items_from_text(content)
            if not success:
                return False, result, ""
            
            pages_info = f" (страницы: {', '.join(map(str, page_numbers))})" if page_numbers else " (все страницы)"
            return True, f"Обработка завершена успешно{pages_info}", result
            
        except Exception as e:
            return False, f"Ошибка обработки: {str(e)}", ""


######################## NEW WITH XLSX AND DOC

# import os
# import logging
# from typing import Tuple
# import google.generativeai as genai # type: ignore
# import PyPDF2  # type: ignore
# import pdfplumber  # type: ignore
# import os
# import logging
# from typing import Tuple
# import google.generativeai as genai # type: ignore
# import PyPDF2  # type: ignore
# import pdfplumber  # type: ignore
# import pandas as pd  # ДОБАВИТЬ ЭТУ СТРОКУ
# import mammoth  # ДОБАВИТЬ ЭТУ СТРОКУ
# from docx import Document  # ДОБАВИТЬ ЭТУ СТРОКУ

# class GeminiDecoder:
#     """Класс для декодирования текста с помощью Gemini API с поддержкой просмотра PDF"""
    
#     def __init__(self):
#         self.model = None
#         self.api_key = None
#         self.page_rotations = {}  # Для хранения поворотов страниц
    
#     def _initialize_api(self, api_key: str) -> bool:
#         """Инициализация Gemini API с переданным ключом"""
#         try:
#             if not api_key:
#                 logging.error("API ключ не предоставлен")
#                 return False
            
#             self.api_key = api_key
#             genai.configure(api_key=self.api_key)
#             self.model = genai.GenerativeModel(model_name="gemini-2.0-flash-exp")
            
#             logging.info("Gemini API успешно инициализирован")
#             return True
            
#         except Exception as e:
#             logging.error(f"Ошибка при инициализации Gemini API: {str(e)}")
#             return False
    
#     def test_connection(self, api_key: str = None) -> Tuple[bool, str]:
#         """Тестирование соединения с Gemini API"""
#         try:
#             # Если передан API ключ, инициализируем API
#             if api_key:
#                 success = self._initialize_api(api_key)
#                 if not success:
#                     return False, "Не удалось инициализировать API с данным ключом"
            
#             if not self.model:
#                 return False, "Модель не инициализирована. Введите корректный API ключ"
            
#             test_prompt = "Напиши одно слово: 'работает'"
#             response = self.model.generate_content(test_prompt)
            
#             if response and response.text:
#                 return True, "✅ Соединение с Gemini API работает"
#             else:
#                 return False, "❌ Нет ответа от Gemini API"
                
#         except Exception as e:
#             return False, f"❌ Ошибка соединения: {str(e)}"
    
#     def _extract_text_from_pdf_pypdf2(self, file_path: str, page_numbers: list = None) -> Tuple[bool, str]:
#         """Извлечение текста из PDF с помощью PyPDF2"""
#         try:
#             text = ""
#             with open(file_path, 'rb') as file:
#                 pdf_reader = PyPDF2.PdfReader(file)
#                 total_pages = len(pdf_reader.pages)
                
#                 # Если не указаны конкретные страницы, обрабатываем все
#                 if page_numbers is None:
#                     pages_to_process = range(total_pages)
#                 else:
#                     # Конвертируем номера страниц (с 1) в индексы (с 0)
#                     pages_to_process = [p-1 for p in page_numbers if 1 <= p <= total_pages]
                
#                 for page_num in pages_to_process:
#                     page = pdf_reader.pages[page_num]
#                     page_text = page.extract_text()
#                     if page_text:
#                         text += f"\n--- Страница {page_num + 1} ---\n"
#                         text += page_text + "\n"
            
#             if text.strip():
#                 return True, text
#             else:
#                 return False, "Не удалось извлечь текст с PyPDF2"
                
#         except Exception as e:
#             return False, f"Ошибка PyPDF2: {str(e)}"
    
#     def _extract_text_from_pdf_pdfplumber(self, file_path: str, page_numbers: list = None) -> Tuple[bool, str]:
#         """Извлечение текста из PDF с помощью pdfplumber (лучше для таблиц) с учетом поворотов"""
#         try:
#             text = ""
#             with pdfplumber.open(file_path) as pdf:
#                 total_pages = len(pdf.pages)
                
#                 # Если не указаны конкретные страницы, обрабатываем все
#                 if page_numbers is None:
#                     pages_to_process = range(total_pages)
#                 else:
#                     # Конвертируем номера страниц (с 1) в индексы (с 0)
#                     pages_to_process = [p-1 for p in page_numbers if 1 <= p <= total_pages]
                
#                 for page_index in pages_to_process:
#                     page = pdf.pages[page_index]
#                     page_num = page_index + 1
                    
#                     # Проверяем есть ли поворот для этой страницы
#                     rotation_angle = self.page_rotations.get(page_num, 0)
#                     if rotation_angle != 0:
#                         # Применяем поворот к странице для корректного извлечения текста
#                         page = page.rotate(rotation_angle)
                    
#                     page_text = ""
                    
#                     # Пытаемся извлечь как таблицу
#                     tables = page.extract_tables()
#                     if tables:
#                         for table in tables:
#                             for row in table:
#                                 if row:  # Проверяем что строка не пустая
#                                     # Объединяем ячейки строки через табуляцию
#                                     row_text = '\t'.join([str(cell) if cell else '' for cell in row])
#                                     page_text += row_text + "\n"
#                     else:
#                         # Если таблиц нет, извлекаем как обычный текст
#                         extracted_text = page.extract_text()
#                         if extracted_text:
#                             page_text += extracted_text + "\n"
                    
#                     if page_text.strip():
#                         rotation_info = f" (повернута на {rotation_angle}°)" if rotation_angle != 0 else ""
#                         text += f"\n--- Страница {page_num}{rotation_info} ---\n"
#                         text += page_text
            
#             if text.strip():
#                 return True, text
#             else:
#                 return False, "Не удалось извлечь текст с pdfplumber"
                
#         except Exception as e:
#             return False, f"Ошибка pdfplumber: {str(e)}"
    
#     # Добавить в gemini_decoder.py в класс GeminiDecoder:

#     def read_xlsx_file(self, file_path: str, sheet_names: list = None) -> Tuple[bool, str]:
#         """Чтение XLSX файла и извлечение содержимого с улучшенной обработкой кодировок"""
#         try:
#             if not os.path.exists(file_path):
#                 return False, f"Файл не найден: {file_path}"
            
#             if not file_path.lower().endswith(('.xlsx', '.xls')):
#                 return False, "Поддерживаются только Excel файлы"
            
#             content = ""
            
#             # Используем openpyxl для лучшей поддержки кодировок
#             try:
#                 import openpyxl
#                 workbook = openpyxl.load_workbook(file_path, data_only=True)
                
#                 # Если не указаны листы, обрабатываем все
#                 sheets_to_process = sheet_names if sheet_names else workbook.sheetnames
                
#                 for sheet_name in sheets_to_process:
#                     if sheet_name in workbook.sheetnames:
#                         worksheet = workbook[sheet_name]
                        
#                         content += f"\n--- Лист: {sheet_name} ---\n"
                        
#                         # Получаем все данные листа
#                         rows_data = []
#                         for row in worksheet.iter_rows(values_only=True):
#                             # Фильтруем пустые строки
#                             filtered_row = [cell for cell in row if cell is not None and str(cell).strip()]
#                             if filtered_row:
#                                 rows_data.append(filtered_row)
                        
#                         if not rows_data:
#                             content += "Лист пустой или не содержит данных\n"
#                             continue
                        
#                         content += f"Найдено строк с данными: {len(rows_data)}\n\n"
                        
#                         # Выводим все строки
#                         for i, row_data in enumerate(rows_data, 1):
#                             row_text = " | ".join([str(cell) for cell in row_data])
#                             content += f"Строка {i}: {row_text}\n"
                        
#                         content += "\n"
                
#                 workbook.close()
                
#             except ImportError:
#                 # Fallback на pandas если openpyxl недоступен
#                 excel_file = pd.ExcelFile(file_path)
#                 sheets_to_process = sheet_names if sheet_names else excel_file.sheet_names
                
#                 for sheet_name in sheets_to_process:
#                     if sheet_name in excel_file.sheet_names:
#                         # Используем разные параметры для лучшего чтения
#                         df = pd.read_excel(excel_file, sheet_name=sheet_name, header=None)
                        
#                         content += f"\n--- Лист: {sheet_name} ---\n"
                        
#                         # Убираем полностью пустые строки и столбцы
#                         df = df.dropna(how='all').dropna(axis=1, how='all')
                        
#                         if df.empty:
#                             content += "Лист пустой после очистки\n"
#                             continue
                        
#                         content += f"Размер данных: {df.shape[0]} строк, {df.shape[1]} столбцов\n\n"
                        
#                         # Преобразуем все данные в текст
#                         for index, row in df.iterrows():
#                             row_values = []
#                             for value in row:
#                                 if pd.notna(value):
#                                     str_value = str(value).strip()
#                                     if str_value:
#                                         row_values.append(str_value)
                            
#                             if row_values:
#                                 content += f"Строка {index + 1}: {' | '.join(row_values)}\n"
                        
#                         content += "\n"
            
#             if content.strip():
#                 print(f"Успешно извлечено содержимое Excel файла ({len(content)} символов)")
#                 return True, content
#             else:
#                 return False, "Excel файл не содержит читаемых данных"
                
#         except Exception as e:
#             print(f"Ошибка чтения Excel: {e}")
#             return False, f"Ошибка чтения Excel файла: {str(e)}"

#     def read_doc_file(self, file_path: str) -> Tuple[bool, str]:
#         """Чтение DOC/DOCX файла и извлечение текста"""
#         try:
#             if not os.path.exists(file_path):
#                 return False, f"Файл не найден: {file_path}"
            
#             if not file_path.lower().endswith(('.doc', '.docx')):
#                 return False, "Поддерживаются только Word документы"
            
#             content = ""
            
#             if file_path.lower().endswith('.docx'):
#                 # Для .docx используем python-docx
#                 from docx import Document
#                 doc = Document(file_path)
                
#                 content += "--- Word документ (.docx) ---\n"
#                 for paragraph in doc.paragraphs:
#                     if paragraph.text.strip():
#                         content += paragraph.text + "\n"
                
#                 # Обрабатываем таблицы
#                 for table in doc.tables:
#                     content += "\n--- Таблица ---\n"
#                     for row in table.rows:
#                         row_data = []
#                         for cell in row.cells:
#                             if cell.text.strip():
#                                 row_data.append(cell.text.strip())
                        
#                         if row_data:
#                             content += " | ".join(row_data) + "\n"
#             else:
#                 # Для .doc используем mammoth
#                 import mammoth
#                 with open(file_path, "rb") as doc_file:
#                     result = mammoth.extract_raw_text(doc_file)
#                     content = "--- Word документ (.doc) ---\n" + result.value
            
#             if content.strip():
#                 return True, content
#             else:
#                 return False, "Не удалось извлечь текст из Word документа"
                
#         except Exception as e:
#             return False, f"Ошибка чтения Word документа: {str(e)}"

#     def process_document_file(self, file_path: str, api_key: str = None, selected_sheets: list = None) -> Tuple[bool, str, str]:
#         """Полная обработка документа (XLSX/DOC/PDF)"""
#         try:
#             if api_key:
#                 success = self._initialize_api(api_key)
#                 if not success:
#                     return False, "Не удалось инициализировать API", ""
            
#             if not self.model:
#                 return False, "API не инициализирован. Введите корректный API ключ", ""
            
#             file_ext = os.path.splitext(file_path)[1].lower()
            
#             if file_ext == '.pdf':
#                 return self.process_file(file_path, api_key)
#             elif file_ext in ['.xlsx', '.xls']:
#                 success, content = self.read_xlsx_file(file_path, selected_sheets)
#                 if not success:
#                     return False, content, ""
                
#                 # СПЕЦИАЛЬНЫЙ ПРОМПТ ДЛЯ EXCEL
#                 success, result = self.extract_items_from_excel(content)
#                 if not success:
#                     return False, result, ""
                
#                 sheets_info = f" (листы: {', '.join(selected_sheets)})" if selected_sheets else " (все листы)"
#                 return True, f"Обработка Excel завершена успешно{sheets_info}", result
                
#             elif file_ext in ['.doc', '.docx']:
#                 success, content = self.read_doc_file(file_path)
#                 if not success:
#                     return False, content, ""
                
#                 # СПЕЦИАЛЬНЫЙ ПРОМПТ ДЛЯ WORD
#                 success, result = self.extract_items_from_word(content)
#                 if not success:
#                     return False, result, ""
                
#                 return True, "Обработка Word документа завершена успешно", result
#             else:
#                 return False, "Неподдерживаемый формат файла", ""
                
#         except Exception as e:
#             return False, f"Ошибка обработки документа: {str(e)}", ""

#     def extract_items_from_excel(self, excel_content: str) -> Tuple[bool, str]:
#         """Специальная обработка Excel файлов"""
#         prompt = f"""
#     Ты анализируешь содержимое Excel файла. Твоя задача - найти все товарные позиции.

#     Excel файлы обычно содержат:
#     - Прайс-листы в табличном формате
#     - Спецификации с колонками: Позиция, Наименование, Артикул, Количество
#     - Каталоги продукции

#     ФОРМАТ ВЫВОДА для каждой найденной позиции:
#     [ТИП] [РАЗМЕР], [СТАНДАРТ] [ХАРАКТЕРИСТИКИ], [КОД], [КОЛИЧЕСТВО] штук

#     Если в файле НЕТ товаров (это обычный документ/отчет), ответь точно:
#     "В данном Excel файле не обнаружено товарных позиций"

#     Содержимое Excel файла:
#     {excel_content}
#     """
        
#         try:
#             response = self.model.generate_content(prompt)
#             if response and response.text:
#                 result = response.text.strip()
#                 return True, result
#             else:
#                 return False, "Пустой ответ от Gemini при обработке Excel"
#         except Exception as e:
#             return False, f"Ошибка обработки Excel: {str(e)}"

#     def extract_items_from_word(self, word_content: str) -> Tuple[bool, str]:
#         """Специальная обработка Word документов"""
#         prompt = f"""
#     Ты анализируешь содержимое Word документа. Твоя задача - найти все товарные позиции.

#     Word документы могут содержать:
#     - Спецификации в виде списков или таблиц
#     - Прайс-листы
#     - Техническое задание с перечнем оборудования
#     - Коммерческие предложения

#     ФОРМАТ ВЫВОДА для каждой найденной позиции:
#     [ТИП] [РАЗМЕР], [СТАНДАРТ] [ХАРАКТЕРИСТИКИ], [КОД], [КОЛИЧЕСТВО] штук

#     Если документ НЕ содержит товаров (это техзадание, инструкция, отчет), ответь точно:
#     "В данном Word документе не обнаружено товарных позиций"

#     Содержимое Word документа:
#     {word_content[:5000]}  # Ограничиваем размер для API
#     """
        
#         try:
#             response = self.model.generate_content(prompt)
#             if response and response.text:
#                 result = response.text.strip()
#                 return True, result
#             else:
#                 return False, "Пустой ответ от Gemini при обработке Word"
#         except Exception as e:
#             return False, f"Ошибка обработки Word: {str(e)}"
    
#     def read_file(self, file_path: str, page_numbers: list = None) -> Tuple[bool, str]:
#         """Чтение PDF файла и извлечение текста с выбранных страниц"""
#         try:
#             # Проверяем что файл существует
#             if not os.path.exists(file_path):
#                 return False, f"Файл не найден: {file_path}"
            
#             # Проверяем что это PDF файл
#             if not file_path.lower().endswith('.pdf'):
#                 return False, "Поддерживаются только PDF файлы"
            
#             # Сначала пробуем pdfplumber (лучше для таблиц)
#             print(f"Попытка извлечения текста с помощью pdfplumber со страниц: {page_numbers if page_numbers else 'все страницы'}...")
#             success, content = self._extract_text_from_pdf_pdfplumber(file_path, page_numbers)
            
#             if success and content.strip():
#                 print("Текст успешно извлечен с помощью pdfplumber")
#                 return True, content
            
#             # Если pdfplumber не сработал, пробуем PyPDF2
#             print(f"Попытка извлечения текста с помощью PyPDF2 со страниц: {page_numbers if page_numbers else 'все страницы'}...")
#             success, content = self._extract_text_from_pdf_pypdf2(file_path, page_numbers)
            
#             if success and content.strip():
#                 print("Текст успешно извлечен с помощью PyPDF2")
#                 return True, content
            
#             return False, "Не удалось извлечь текст из PDF файла"
            
#         except Exception as e:
#             return False, f"Ошибка чтения PDF файла: {str(e)}"
    
#     def extract_items_from_text(self, text_content: str) -> Tuple[bool, str]:
#         """Извлечение изделий из текста с помощью Gemini"""
#         try:
#             if not self.model:
#                 return False, "Модель Gemini не инициализирована"
            
#             prompt = (
#                 "Ты профессиональный специалист по извлечению данных из технических документов. "
#                 "Твоя задача — извлечь АБСОЛЮТНО ВСЕ товарные позиции из документа без исключений.\n\n"
                
#                 "ВАЖНО: Обрабатывай ВСЕ страницы документа полностью! Не останавливайся на первой странице!\n\n"
                
#                 "ТИПЫ ДОКУМЕНТОВ:\n"
#                 "1. ПРАЙС-ЛИСТЫ: строки вида '[АРТИКУЛ] [КОД] [НАИМЕНОВАНИЕ] [ЕДИНИЦА] [КОЛ-ВО] [ЦЕНЫ]'\n"
#                 "2. СПЕЦИФИКАЦИИ: табличный формат с колонками 'Позиция', 'Наименование', 'Код', 'Количество' и т.д.\n"
#                 "3. КАТАЛОГИ: любой другой формат с техническими изделиями\n\n"
                
#                 "ПРАВИЛА ОПРЕДЕЛЕНИЯ ТИПА ИЗДЕЛИЯ:\n"
#                 "- Код ШМ/ШМУ = ШАЙБА (даже если в тексте написано 'болт'!)\n"
#                 "- Код ШП = ШПИЛЬКА\n"
#                 "- Код Б/БМ = БОЛТ\n"
#                 "- Код В/ВМ = ВИНТ\n"
#                 "- По названию: 'Лоток' = ЛОТОК, 'Крышка' = КРЫШКА, 'Соединитель' = СОЕДИНИТЕЛЬ и т.д.\n\n"
                
#                 "АЛГОРИТМ РАБОТЫ:\n"
#                 "1. Определи тип документа (прайс-лист, спецификация или каталог)\n"
#                 "2. Просмотри ВЕСЬ документ от начала до конца\n"
#                 "3. Найди ВСЕ строки с товарными позициями\n"
#                 "4. Для ПРАЙС-ЛИСТОВ: ищи строки с числовым артикулом в начале\n"
#                 "5. Для СПЕЦИФИКАЦИЙ: ищи строки в таблице с позициями (игнорируй заголовки)\n"
#                 "6. Для каждой позиции извлеки:\n"
#                 "   - Правильный тип изделия\n"
#                 "   - Размеры/характеристики\n"
#                 "   - Стандарт и покрытие\n"
#                 "   - Код изделия\n"
#                 "   - Количество (из колонки 'Количество' или фразы '(в упаковке X шт)')\n\n"
                
#                 "ФОРМАТ ВЫВОДА:\n"
#                 "[ТИП] [РАЗМЕР], [СТАНДАРТ] [ХАРАКТЕРИСТИКИ], [КОД], [КОЛИЧЕСТВО] штук\n\n"
                
#                 "ПРИМЕРЫ ДЛЯ ПРАЙС-ЛИСТОВ:\n"
#                 "Шайба 10, ГОСТ 11371 гальван. цинк, ШМ-10-ГОСТ-ЭЦ, 100 штук\n"
#                 "Шпилька М6х2000, DIN 975 класс прочности 4.6 гальван. цинк, ШП-6х2000.46-DIN-ЭЦ, 25 штук\n\n"
                
#                 "ПРИМЕРЫ ДЛЯ СПЕЦИФИКАЦИЙ:\n"
#                 "Лоток 300х80х3000, толщ. 1,5 мм Сендзимир цинк, НЛО-300х80х3000-1,5-СЦ, 87 штук\n"
#                 "Винт М6х12, DIN 7985 класс прочности 4.8 гальван. цинк, ВМ-6х12.48-DIN-ЭЦ, 168 штук\n"
#                 "Соединитель лотковый универсальный, для лотка высотой 80 мм толщ. 1,0 мм, СЛУМ-80-1,0-СЦ, 32 штуки\n\n"
                
#                 "КРИТИЧЕСКИ ВАЖНО:\n"
#                 "- Обработай ВСЕ строки с товарами, включая последние на каждой странице\n"
#                 "- ВСЕГДА указывай количество из колонки 'Количество' в спецификациях\n"
#                 "- В спецификациях игнорируй строки-заголовки ('Лотки', 'Метизы', 'Подвесы' и т.д.)\n"
#                 "- Обрабатывай только строки с конкретными изделиями\n"
#                 "- Если количество не найдено, пиши 'нет данных'\n"
#                 "- Исправляй неправильные названия типов (ШМУ = шайба, не болт!)\n"
#                 "- Не пропускай ни одной позиции\n"
#                 "- Выводи только итоговые строки, без пояснений и заголовков\n\n"
                
#                 f"Текст для анализа:\n{text_content}"
#             )
            
#             response = self.model.generate_content(prompt)
            
#             if response and response.text:
#                 result = response.text.strip()
                
#                 # Очищаем результат от возможных артефактов
#                 lines = result.split('\n')
#                 cleaned_lines = []
                
#                 for line in lines:
#                     line = line.strip()
#                     # Пропускаем пустые строки и строки с заголовками
#                     if line and not line.startswith('#') and not line.startswith('**') and ',' in line:
#                         # Убираем markdown форматирование если есть
#                         line = line.replace('**', '').replace('*', '')
#                         cleaned_lines.append(line)
                
#                 return True, '\n'.join(cleaned_lines)
#             else:
#                 return False, "Пустой ответ от Gemini"
                
#         except Exception as e:
#             return False, f"Ошибка обработки: {str(e)}"
    
#     def process_file(self, file_path: str, api_key: str = None, page_numbers: list = None, page_rotations: dict = None) -> Tuple[bool, str, str]:
#         """Полная обработка PDF файла с выбранных страниц"""
#         try:
#             # Если передан API ключ, инициализируем API
#             if api_key:
#                 success = self._initialize_api(api_key)
#                 if not success:
#                     return False, "Не удалось инициализировать API", ""
            
#             # Проверяем что модель инициализирована
#             if not self.model:
#                 return False, "API не инициализирован. Введите корректный API ключ", ""
            
#             # Сохраняем информацию о поворотах страниц если передана
#             if page_rotations:
#                 self.page_rotations = page_rotations
            
#             success, content = self.read_file(file_path, page_numbers)
#             if not success:
#                 return False, content, ""
            
#             success, result = self.extract_items_from_text(content)
#             if not success:
#                 return False, result, ""
            
#             pages_info = f" (страницы: {', '.join(map(str, page_numbers))})" if page_numbers else " (все страницы)"
#             return True, f"Обработка завершена успешно{pages_info}", result
            
#         except Exception as e:
#             return False, f"Ошибка обработки: {str(e)}", ""

