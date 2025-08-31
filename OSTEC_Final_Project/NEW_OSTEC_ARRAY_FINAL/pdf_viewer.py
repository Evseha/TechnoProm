import fitz  # type: ignore # PyMuPDF
from PIL import Image
import io
import gradio as gr


class PDFViewer:
    """Класс для просмотра PDF с выбором страниц"""
    
    def __init__(self):
        self.current_pdf = None
        self.current_pdf_path = None
        self.total_pages = 0
        self.pages_cache = {}
        self.selected_pages = set()  # Для хранения выбранных страниц
        self.page_rotations = {}  # Для хранения поворотов страниц: {page_num: rotation_angle}
    
    def load_pdf(self, pdf_file):
        """Загружает PDF файл и возвращает первую страницу"""
        if pdf_file is None:
            return None, "Файл не выбран", 0, gr.update(maximum=0, value=0)
        
        try:
            # Открываем PDF с помощью PyMuPDF
            self.current_pdf = fitz.open(pdf_file.name)
            self.total_pages = len(self.current_pdf)
            self.current_pdf_path = pdf_file.name
            
            # Очищаем кэш и выбранные страницы при загрузке нового файла
            self.pages_cache = {}
            self.selected_pages = set()
            self.page_rotations = {}  # Очищаем повороты страниц
            
            # Получаем первую страницу
            page_image = self.get_page_image(1)
            
            info_text = f"PDF загружен успешно. Всего страниц: {self.total_pages}"
            
            return page_image, info_text, 1, gr.update(maximum=self.total_pages, value=1)
            
        except Exception as e:
            return None, f"Ошибка при загрузке PDF: {str(e)}", 0, gr.update(maximum=0, value=0)
    
    def get_page_image(self, page_num, thumbnail=False):
        """Конвертирует страницу PDF в изображение с учетом поворота"""
        if self.current_pdf is None:
            return None
        
        # Получаем угол поворота для этой страницы
        rotation_angle = self.page_rotations.get(page_num, 0)
        
        # Проверяем кэш (разные ключи для обычных изображений и миниатюр с учетом поворота)
        cache_key = f"{page_num}_thumb_{rotation_angle}" if thumbnail else f"{page_num}_{rotation_angle}"
        if cache_key in self.pages_cache:
            return self.pages_cache[cache_key]
        
        try:
            # Получаем страницу (нумерация с 0 в PyMuPDF)
            page = self.current_pdf[page_num - 1]
            
            # Устанавливаем масштаб
            if thumbnail:
                mat = fitz.Matrix(0.5, 0.5)  # Меньший масштаб для миниатюр
            else:
                mat = fitz.Matrix(2.0, 2.0)  # Увеличиваем в 2 раза для основного просмотра
            
            # Применяем поворот если нужно
            if rotation_angle != 0:
                mat = mat * fitz.Matrix(rotation_angle)
            
            pix = page.get_pixmap(matrix=mat)
            
            # Конвертируем в PIL Image
            img_data = pix.tobytes("ppm")
            img = Image.open(io.BytesIO(img_data))
            
            # Кэшируем страницу
            self.pages_cache[cache_key] = img
            return img
                
        except Exception as e:
            print(f"Ошибка при конвертации страницы {page_num}: {str(e)}")
            return None
    
    def generate_thumbnails(self):
        """Генерирует миниатюры всех страниц"""
        thumbnails = []
        for page_num in range(1, self.total_pages + 1):
            thumbnail = self.get_page_image(page_num, thumbnail=True)
            if thumbnail:
                # Добавляем маркер выбора и поворота к названию
                rotation_angle = self.page_rotations.get(page_num, 0)
                rotation_symbol = ""
                if rotation_angle == 90:
                    rotation_symbol = " ↻"
                elif rotation_angle == 180:
                    rotation_symbol = " ↓"
                elif rotation_angle == 270:
                    rotation_symbol = " ↺"
                
                base_label = f"Страница {page_num}{rotation_symbol}"
                label = f"✅ {base_label}" if page_num in self.selected_pages else base_label
                thumbnails.append((thumbnail, label))
        return thumbnails
    
    def toggle_page_selection(self, page_num):
        """Переключает выбор страницы"""
        if page_num in self.selected_pages:
            self.selected_pages.remove(page_num)
        else:
            self.selected_pages.add(page_num)
        
        return list(self.selected_pages)
    
    def select_all_pages(self):
        """Выбирает все страницы"""
        self.selected_pages = set(range(1, self.total_pages + 1))
        return list(self.selected_pages)
    
    def clear_selection(self):
        """Очищает выбор страниц"""
        self.selected_pages = set()
        return list(self.selected_pages)
    
    def navigate_page(self, page_num):
        """Навигация по страницам"""
        if self.current_pdf is None or page_num < 1 or page_num > self.total_pages:
            return None, f"Страница {page_num} недоступна"
        
        page_image = self.get_page_image(page_num)
        rotation_angle = self.page_rotations.get(page_num, 0)
        rotation_info = f" (повернута на {rotation_angle}°)" if rotation_angle != 0 else ""
        info = f"Страница {page_num} из {self.total_pages}{rotation_info}"
        
        return page_image, info
    
    def rotate_page(self, page_num, clockwise=True):
        """Поворачивает страницу на 90 градусов"""
        if self.current_pdf is None or page_num < 1 or page_num > self.total_pages:
            return None, f"Страница {page_num} недоступна"
        
        # Получаем текущий угол поворота
        current_rotation = self.page_rotations.get(page_num, 0)
        
        # Вычисляем новый угол поворота
        if clockwise:
            new_rotation = (current_rotation + 90) % 360
        else:
            new_rotation = (current_rotation - 90) % 360
        
        # Сохраняем новый угол поворота
        self.page_rotations[page_num] = new_rotation
        
        # Очищаем кэш для этой страницы (чтобы пересоздать с новым поворотом)
        keys_to_remove = [key for key in self.pages_cache.keys() 
                         if str(key).startswith(f"{page_num}_")]
        for key in keys_to_remove:
            del self.pages_cache[key]
        
        # Получаем обновленное изображение
        page_image = self.get_page_image(page_num)
        rotation_info = f" (повернута на {new_rotation}°)" if new_rotation != 0 else ""
        info = f"Страница {page_num} из {self.total_pages}{rotation_info}"
        
        return page_image, info
    
    def reset_page_rotation(self, page_num):
        """Сбрасывает поворот страницы"""
        if self.current_pdf is None or page_num < 1 or page_num > self.total_pages:
            return None, f"Страница {page_num} недоступна"
        
        # Удаляем поворот для этой страницы
        if page_num in self.page_rotations:
            del self.page_rotations[page_num]
        
        # Очищаем кэш для этой страницы
        keys_to_remove = [key for key in self.pages_cache.keys() 
                         if str(key).startswith(f"{page_num}_")]
        for key in keys_to_remove:
            del self.pages_cache[key]
        
        # Получаем обновленное изображение
        page_image = self.get_page_image(page_num)
        info = f"Страница {page_num} из {self.total_pages}"
        
        return page_image, info
    
    def get_rotation_info(self):
        """Возвращает информацию о повернутых страницах"""
        if not self.page_rotations:
            return "Нет повернутых страниц"
        
        rotated_pages = []
        for page_num, angle in sorted(self.page_rotations.items()):
            if angle != 0:
                rotated_pages.append(f"Страница {page_num}: {angle}°")
        
        if rotated_pages:
            return "Повернутые страницы: " + ", ".join(rotated_pages)
        else:
            return "Нет повернутых страниц"

#################################### WITH XLSX AND DOC

# import fitz  # type: ignore # PyMuPDF
# from PIL import Image
# import io
# import gradio as gr


# class PDFViewer:
#     """Класс для просмотра PDF с выбором страниц"""
    
#     def __init__(self):
#         self.current_pdf = None
#         self.current_pdf_path = None
#         self.total_pages = 0
#         self.pages_cache = {}
#         self.selected_pages = set()  # Для хранения выбранных страниц
#         self.page_rotations = {}  # Для хранения поворотов страниц: {page_num: rotation_angle}
    
#     def load_pdf(self, pdf_file):
#         """Загружает PDF файл и возвращает первую страницу"""
#         if pdf_file is None:
#             return None, "Файл не выбран", 0, gr.update(maximum=0, value=0)
        
#         try:
#             # Открываем PDF с помощью PyMuPDF
#             self.current_pdf = fitz.open(pdf_file.name)
#             self.total_pages = len(self.current_pdf)
#             self.current_pdf_path = pdf_file.name
            
#             # Очищаем кэш и выбранные страницы при загрузке нового файла
#             self.pages_cache = {}
#             self.selected_pages = set()
#             self.page_rotations = {}  # Очищаем повороты страниц
            
#             # Получаем первую страницу
#             page_image = self.get_page_image(1)
            
#             info_text = f"PDF загружен успешно. Всего страниц: {self.total_pages}"
            
#             return page_image, info_text, 1, gr.update(maximum=self.total_pages, value=1)
            
#         except Exception as e:
#             return None, f"Ошибка при загрузке PDF: {str(e)}", 0, gr.update(maximum=0, value=0)
    
#     def get_page_image(self, page_num, thumbnail=False):
#         """Конвертирует страницу PDF в изображение с учетом поворота"""
#         if self.current_pdf is None:
#             return None
        
#         # Получаем угол поворота для этой страницы
#         rotation_angle = self.page_rotations.get(page_num, 0)
        
#         # Проверяем кэш (разные ключи для обычных изображений и миниатюр с учетом поворота)
#         cache_key = f"{page_num}_thumb_{rotation_angle}" if thumbnail else f"{page_num}_{rotation_angle}"
#         if cache_key in self.pages_cache:
#             return self.pages_cache[cache_key]
        
#         try:
#             # Получаем страницу (нумерация с 0 в PyMuPDF)
#             page = self.current_pdf[page_num - 1]
            
#             # Устанавливаем масштаб
#             if thumbnail:
#                 mat = fitz.Matrix(0.5, 0.5)  # Меньший масштаб для миниатюр
#             else:
#                 mat = fitz.Matrix(2.0, 2.0)  # Увеличиваем в 2 раза для основного просмотра
            
#             # Применяем поворот если нужно
#             if rotation_angle != 0:
#                 mat = mat * fitz.Matrix(rotation_angle)
            
#             pix = page.get_pixmap(matrix=mat)
            
#             # Конвертируем в PIL Image
#             img_data = pix.tobytes("ppm")
#             img = Image.open(io.BytesIO(img_data))
            
#             # Кэшируем страницу
#             self.pages_cache[cache_key] = img
#             return img
                
#         except Exception as e:
#             print(f"Ошибка при конвертации страницы {page_num}: {str(e)}")
#             return None
    
#     def generate_thumbnails(self):
#         """Генерирует миниатюры всех страниц"""
#         thumbnails = []
#         for page_num in range(1, self.total_pages + 1):
#             thumbnail = self.get_page_image(page_num, thumbnail=True)
#             if thumbnail:
#                 # Добавляем маркер выбора и поворота к названию
#                 rotation_angle = self.page_rotations.get(page_num, 0)
#                 rotation_symbol = ""
#                 if rotation_angle == 90:
#                     rotation_symbol = " ↻"
#                 elif rotation_angle == 180:
#                     rotation_symbol = " ↓"
#                 elif rotation_angle == 270:
#                     rotation_symbol = " ↺"
                
#                 base_label = f"Страница {page_num}{rotation_symbol}"
#                 label = f"✅ {base_label}" if page_num in self.selected_pages else base_label
#                 thumbnails.append((thumbnail, label))
#         return thumbnails
    
#     def toggle_page_selection(self, page_num):
#         """Переключает выбор страницы"""
#         if page_num in self.selected_pages:
#             self.selected_pages.remove(page_num)
#         else:
#             self.selected_pages.add(page_num)
        
#         return list(self.selected_pages)
    
#     def select_all_pages(self):
#         """Выбирает все страницы"""
#         self.selected_pages = set(range(1, self.total_pages + 1))
#         return list(self.selected_pages)
    
#     def clear_selection(self):
#         """Очищает выбор страниц"""
#         self.selected_pages = set()
#         return list(self.selected_pages)
    
#     def navigate_page(self, page_num):
#         """Навигация по страницам"""
#         if self.current_pdf is None or page_num < 1 or page_num > self.total_pages:
#             return None, f"Страница {page_num} недоступна"
        
#         page_image = self.get_page_image(page_num)
#         rotation_angle = self.page_rotations.get(page_num, 0)
#         rotation_info = f" (повернута на {rotation_angle}°)" if rotation_angle != 0 else ""
#         info = f"Страница {page_num} из {self.total_pages}{rotation_info}"
        
#         return page_image, info
    
#     def rotate_page(self, page_num, clockwise=True):
#         """Поворачивает страницу на 90 градусов"""
#         if self.current_pdf is None or page_num < 1 or page_num > self.total_pages:
#             return None, f"Страница {page_num} недоступна"
        
#         # Получаем текущий угол поворота
#         current_rotation = self.page_rotations.get(page_num, 0)
        
#         # Вычисляем новый угол поворота
#         if clockwise:
#             new_rotation = (current_rotation + 90) % 360
#         else:
#             new_rotation = (current_rotation - 90) % 360
        
#         # Сохраняем новый угол поворота
#         self.page_rotations[page_num] = new_rotation
        
#         # Очищаем кэш для этой страницы (чтобы пересоздать с новым поворотом)
#         keys_to_remove = [key for key in self.pages_cache.keys() 
#                          if str(key).startswith(f"{page_num}_")]
#         for key in keys_to_remove:
#             del self.pages_cache[key]
        
#         # Получаем обновленное изображение
#         page_image = self.get_page_image(page_num)
#         rotation_info = f" (повернута на {new_rotation}°)" if new_rotation != 0 else ""
#         info = f"Страница {page_num} из {self.total_pages}{rotation_info}"
        
#         return page_image, info
    
#     def reset_page_rotation(self, page_num):
#         """Сбрасывает поворот страницы"""
#         if self.current_pdf is None or page_num < 1 or page_num > self.total_pages:
#             return None, f"Страница {page_num} недоступна"
        
#         # Удаляем поворот для этой страницы
#         if page_num in self.page_rotations:
#             del self.page_rotations[page_num]
        
#         # Очищаем кэш для этой страницы
#         keys_to_remove = [key for key in self.pages_cache.keys() 
#                          if str(key).startswith(f"{page_num}_")]
#         for key in keys_to_remove:
#             del self.pages_cache[key]
        
#         # Получаем обновленное изображение
#         page_image = self.get_page_image(page_num)
#         info = f"Страница {page_num} из {self.total_pages}"
        
#         return page_image, info
    
#     def get_rotation_info(self):
#         """Возвращает информацию о повернутых страницах"""
#         if not self.page_rotations:
#             return "Нет повернутых страниц"
        
#         rotated_pages = []
#         for page_num, angle in sorted(self.page_rotations.items()):
#             if angle != 0:
#                 rotated_pages.append(f"Страница {page_num}: {angle}°")
        
#         if rotated_pages:
#             return "Повернутые страницы: " + ", ".join(rotated_pages)
#         else:
#             return "Нет повернутых страниц"