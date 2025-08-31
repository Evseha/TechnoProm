
######################## пути, все определяется автоматически! 

import os
import subprocess
import platform
import shutil
import pandas as pd
from docx2pdf import convert as docx2pdf_convert

class DocumentConverter:
    def __init__(self, output_dir="converted_pdfs"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Автоопределение пути к LibreOffice
        self.soffice_path = self._find_libreoffice_path()
    
    def _find_libreoffice_path(self):
        """Автоматическое определение пути к LibreOffice на разных системах"""
        system = platform.system()
        
        if system == "Windows":
            # Возможные пути на Windows
            possible_paths = [
                r"C:\Program Files\LibreOffice\program\soffice.exe",
                r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
            ]
            
            for path in possible_paths:
                if os.path.exists(path):
                    print(f"LibreOffice найден: {path}")
                    return path
            
            # Проверяем PATH
            if shutil.which("soffice"):
                print("LibreOffice найден в PATH")
                return "soffice"
            
            print("LibreOffice не найден на Windows!")
            return None
            
        elif system == "Linux" or system == "Darwin":  # Linux или macOS
            # Проверяем стандартную команду
            if shutil.which("libreoffice"):
                print("LibreOffice найден в системе")
                return "libreoffice"
            elif shutil.which("soffice"):
                print("LibreOffice найден как soffice")
                return "soffice"
            
            print("LibreOffice не найден в системе!")
            return None
        
        else:
            print(f"Неподдерживаемая система: {system}")
            return None
    
    def convert(self, input_file: str) -> str:
        """
        Универсальная конвертация документа в PDF
        """
        ext = os.path.splitext(input_file)[1].lower()
        output_file = os.path.join(
            self.output_dir, 
            os.path.splitext(os.path.basename(input_file))[0] + ".pdf"
        )

        # Если уже PDF - возвращаем как есть
        if ext == ".pdf":
            return input_file

        # Попытка конвертации Word через docx2pdf (только Windows)
        if ext in [".docx", ".doc"] and platform.system() == "Windows":
            try:
                print(f"Пробуем docx2pdf для {input_file}")
                docx2pdf_convert(input_file, output_file)
                if os.path.exists(output_file):
                    return output_file
            except Exception as e:
                print(f"docx2pdf не сработал: {e}")

        # Excel файлы - специальная обработка
        if ext in [".xlsx", ".xls"]:
            ungrouped_file = self._ungroup_excel_completely(input_file)
            return self._convert_with_libreoffice(ungrouped_file)

        # Все остальные форматы через LibreOffice
        return self._convert_with_libreoffice(input_file)

    def _convert_with_libreoffice(self, input_file: str) -> str:
        """Конвертация через LibreOffice с универсальной поддержкой систем"""
        
        if not self.soffice_path:
            raise RuntimeError("LibreOffice не найден! Установите LibreOffice.")
        
        try:
            print(f"Конвертируем в PDF: {input_file}")
            
            # Создаем абсолютные пути
            input_file = os.path.abspath(input_file)
            output_dir = os.path.abspath(self.output_dir)
            
            print(f"Входной файл: {input_file}")
            print(f"Выходная папка: {output_dir}")
            
            # Команда для выполнения
            cmd = [
                self.soffice_path, 
                "--headless", 
                "--convert-to", "pdf", 
                "--outdir", output_dir, 
                input_file
            ]
            
            print(f"Выполняем: {' '.join(cmd)}")
            
            # Выполнение с таймаутом
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120  # Увеличенный таймаут
            )
            
            print(f"Код возврата: {result.returncode}")
            if result.stdout:
                print(f"Вывод: {result.stdout}")
            if result.stderr:
                print(f"Ошибки: {result.stderr}")
            
            if result.returncode != 0:
                raise subprocess.CalledProcessError(
                    result.returncode, cmd, result.stdout, result.stderr
                )
            
            # Проверяем создание выходного файла
            output_file = os.path.join(
                output_dir, 
                os.path.splitext(os.path.basename(input_file))[0] + ".pdf"
            )
            
            if not os.path.exists(output_file):
                raise RuntimeError(f"PDF не был создан: {output_file}")
            
            # Удаляем временные файлы
            self._cleanup_temp_file(input_file)
            
            print(f"PDF создан: {output_file}")
            return output_file
            
        except subprocess.TimeoutExpired:
            raise RuntimeError("Превышен таймаут конвертации (120 сек)")
        except subprocess.CalledProcessError as e:
            error_msg = f"LibreOffice завершился с ошибкой {e.returncode}"
            if e.stderr:
                error_msg += f": {e.stderr}"
            raise RuntimeError(error_msg)
        except Exception as e:
            raise RuntimeError(f"Ошибка конвертации: {str(e)}")
    
    def _cleanup_temp_file(self, file_path):
        """Очистка временных файлов"""
        if any(prefix in os.path.basename(file_path) for prefix in ["ungrouped_", "alt_ungrouped_"]):
            try:
                os.remove(file_path)
                print(f"Удален временный файл: {file_path}")
            except Exception as e:
                print(f"Не удалось удалить временный файл: {e}")

    # Методы для Excel остаются без изменений
    def _ungroup_excel_completely(self, excel_file: str) -> str:
        """Полная разгруппировка Excel файла"""
        try:
            print("Полная разгруппировка Excel файла...")
            
            all_sheets = pd.read_excel(excel_file, sheet_name=None, header=None)
            
            new_file = os.path.join(
                self.output_dir,
                f"ungrouped_{os.path.basename(excel_file)}"
            )
            
            with pd.ExcelWriter(new_file, engine='xlsxwriter') as writer:
                for sheet_name, df in all_sheets.items():
                    print(f"Обрабатываем лист: {sheet_name}")
                    print(f"   Размер: {df.shape[0]} строк x {df.shape[1]} столбцов")
                    
                    df = df.dropna(how='all')
                    df.to_excel(writer, sheet_name=sheet_name, index=False, header=False)
                    
                    worksheet = writer.sheets[sheet_name]
                    worksheet.outline_settings(True, True, True, True)
                    
                    for i, col in enumerate(df.columns):
                        max_len = max(
                            df[col].astype(str).apply(len).max(),
                            len(str(col))
                        )
                        worksheet.set_column(i, i, min(max_len + 2, 50))
            
            print(f"Новый Excel создан: {new_file}")
            return new_file
            
        except Exception as e:
            print(f"Ошибка разгруппировки: {e}")
            return self._ungroup_excel_alternative(excel_file)

    def _ungroup_excel_alternative(self, excel_file: str) -> str:
        """Альтернативный метод разгруппировки"""
        try:
            print("Альтернативная разгруппировка...")
            
            all_sheets = pd.read_excel(
                excel_file, 
                sheet_name=None, 
                header=None,
                skiprows=None,
                na_filter=False,
                keep_default_na=False
            )
            
            new_file = os.path.join(
                self.output_dir,
                f"alt_ungrouped_{os.path.basename(excel_file)}"
            )
            
            with pd.ExcelWriter(new_file, engine='openpyxl') as writer:
                for sheet_name, df in all_sheets.items():
                    print(f"Альт. обработка листа: {sheet_name}")
                    df.to_excel(writer, sheet_name=sheet_name, index=False, header=False)
            
            print(f"Альтернативный файл создан: {new_file}")
            return new_file
            
        except Exception as e:
            print(f"Альтернативный метод не сработал: {e}")
            return excel_file
#####################################################################
# import os
# import subprocess
# import pandas as pd
# from docx2pdf import convert as docx2pdf_convert # type: ignore

# class DocumentConverter:
#     def __init__(self, output_dir="converted_pdfs"):
#         self.output_dir = output_dir
#         os.makedirs(self.output_dir, exist_ok=True)

#     def convert(self, input_file: str) -> str:
#         """
#         Универсальная конвертация документа в PDF.
#         Поддержка: PDF, DOCX, DOC, XLSX, PPTX, TXT, CSV и др.
#         Возвращает путь к PDF.
#         """
#         ext = os.path.splitext(input_file)[1].lower()
#         output_file = os.path.join(
#             self.output_dir, os.path.splitext(os.path.basename(input_file))[0] + ".pdf"
#         )

#         # Если уже PDF → возвращаем сразу
#         if ext == ".pdf":
#             return input_file

#         # DOCX / DOC → через docx2pdf (Windows), fallback на LibreOffice
#         if ext in [".docx", ".doc"]:
#             try:
#                 docx2pdf_convert(input_file, output_file)
#                 return output_file
#             except Exception as e:
#                 print("Ошибка docx2pdf, fallback на LibreOffice:", e)

#         # XLSX / XLS → специальная обработка для раскрытия ВСЕХ данных
#         if ext in [".xlsx", ".xls"]:
#             ungrouped_file = self._ungroup_excel_completely(input_file)
#             return self._convert_with_libreoffice(ungrouped_file)

#         # Все остальные (PPTX, TXT, CSV, ODT, ODS и др.)
#         return self._convert_with_libreoffice(input_file)

#     def _ungroup_excel_completely(self, excel_file: str) -> str:
#         """
#         РАДИКАЛЬНЫЙ метод: читаем ВСЕ данные из Excel и пересоздаем файл БЕЗ ГРУПП
#         """
#         try:
#             print("Полная разгруппировка Excel файла...")
            
#             # Читаем ВСЕ листы из Excel
#             all_sheets = pd.read_excel(excel_file, sheet_name=None, header=None)
            
#             # Создаем новый файл без групп
#             new_file = os.path.join(
#                 self.output_dir,
#                 f"ungrouped_{os.path.basename(excel_file)}"
#             )
            
#             with pd.ExcelWriter(new_file, engine='xlsxwriter') as writer:
#                 for sheet_name, df in all_sheets.items():
#                     print(f"Обрабатываем лист: {sheet_name}")
#                     print(f"   Размер: {df.shape[0]} строк x {df.shape[1]} столбцов")
                    
#                     # Убираем пустые строки только в конце
#                     df = df.dropna(how='all')
                    
#                     # Записываем БЕЗ индекса и заголовков (как есть)
#                     df.to_excel(writer, sheet_name=sheet_name, index=False, header=False)
                    
#                     # Получаем worksheet для настройки
#                     worksheet = writer.sheets[sheet_name]
                    
#                     # УБИРАЕМ ВСЕ группировки
#                     worksheet.outline_settings(True, True, True, True)
                    
#                     # Автоширина столбцов
#                     for i, col in enumerate(df.columns):
#                         # Находим максимальную ширину в столбце
#                         max_len = max(
#                             df[col].astype(str).apply(len).max(),
#                             len(str(col))
#                         )
#                         worksheet.set_column(i, i, min(max_len + 2, 50))
            
#             print(f"Новый Excel БЕЗ ГРУПП создан: {new_file}")
#             print(f"Обработано листов: {len(all_sheets)}")
            
#             return new_file
            
#         except Exception as e:
#             print(f"Ошибка разгруппировки: {e}")
#             print("Пробуем альтернативный метод...")
#             return self._ungroup_excel_alternative(excel_file)

#     def _ungroup_excel_alternative(self, excel_file: str) -> str:
#         """
#         Альтернативный метод: читаем Excel с пропуском пустых строк
#         """
#         try:
#             print("Альтернативная разгруппировка...")
            
#             # Читаем с настройками для максимального захвата данных
#             all_sheets = pd.read_excel(
#                 excel_file, 
#                 sheet_name=None, 
#                 header=None,
#                 skiprows=None,
#                 na_filter=False,  # Не фильтруем NaN
#                 keep_default_na=False  # Сохраняем пустые как строки
#             )
            
#             new_file = os.path.join(
#                 self.output_dir,
#                 f"alt_ungrouped_{os.path.basename(excel_file)}"
#             )
            
#             with pd.ExcelWriter(new_file, engine='openpyxl') as writer:
#                 for sheet_name, df in all_sheets.items():
#                     print(f"Альт. обработка листа: {sheet_name}")
#                     print(f"   Исходный размер: {df.shape}")
                    
#                     # НЕ удаляем пустые строки - сохраняем всё как есть
#                     df.to_excel(writer, sheet_name=sheet_name, index=False, header=False)
                    
#                     print(f"   Сохранено: {df.shape[0]} строк")
            
#             print(f"Альтернативный файл создан: {new_file}")
#             return new_file
            
#         except Exception as e:
#             print(f"И альтернативный метод не сработал: {e}")
#             print("Используем оригинальный файл")
#             return excel_file

#     # def _convert_with_libreoffice(self, input_file: str) -> str:
#     #     """ Внутренний метод конвертации через LibreOffice """
#     #     try:
#     #         print(f"Конвертируем в PDF: {input_file}")
            
#     #         subprocess.run(
#     #             ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", self.output_dir, input_file],
#     #             check=True
#     #         )
            
#     #         output_file = os.path.join(
#     #             self.output_dir, 
#     #             os.path.splitext(os.path.basename(input_file))[0] + ".pdf"
#     #         )
            
#     #         # Удаляем временный файл если он был создан
#     #         if any(prefix in os.path.basename(input_file) for prefix in ["ungrouped_", "alt_ungrouped_"]):
#     #             try:
#     #                 os.remove(input_file)
#     #                 print(f"Удален временный файл: {input_file}")
#     #             except:
#     #                 pass
            
#     #         print(f"PDF создан: {output_file}")
#     #         return output_file
            
#     #     except Exception as e:
#     #         raise RuntimeError(f"Ошибка LibreOffice при конвертации {input_file}: {e}")
    
#     def _convert_with_libreoffice(self, input_file: str) -> str:
#         """ Внутренний метод конвертации через LibreOffice """
#         try:
#             print(f"Конвертируем в PDF: {input_file}")
            
#             # Используем полный путь к soffice.exe
#             soffice_path = r"C:\Program Files\LibreOffice\program\soffice.exe"
            
#             # Проверяем что файл существует
#             if not os.path.exists(soffice_path):
#                 raise RuntimeError(f"LibreOffice не найден по пути: {soffice_path}")
            
#             # Создаем абсолютные пути
#             input_file = os.path.abspath(input_file)
#             output_dir = os.path.abspath(self.output_dir)
            
#             print(f"Входной файл: {input_file}")
#             print(f"Выходная папка: {output_dir}")
            
#             # Выполняем конвертацию
#             cmd = [soffice_path, "--headless", "--convert-to", "pdf", "--outdir", output_dir, input_file]
#             print(f"Выполняем команду: {' '.join(cmd)}")
            
#             result = subprocess.run(
#                 cmd,
#                 capture_output=True,
#                 text=True,
#                 timeout=60
#             )
            
#             print(f"Код возврата: {result.returncode}")
#             if result.stdout:
#                 print(f"STDOUT: {result.stdout}")
#             if result.stderr:
#                 print(f"STDERR: {result.stderr}")
            
#             if result.returncode != 0:
#                 raise subprocess.CalledProcessError(result.returncode, cmd, result.stdout, result.stderr)
            
#             output_file = os.path.join(
#                 output_dir, 
#                 os.path.splitext(os.path.basename(input_file))[0] + ".pdf"
#             )
            
#             # Проверяем что файл создан
#             if not os.path.exists(output_file):
#                 raise RuntimeError(f"PDF файл не был создан: {output_file}")
            
#             # Удаляем временный файл если он был создан
#             if any(prefix in os.path.basename(input_file) for prefix in ["ungrouped_", "alt_ungrouped_"]):
#                 try:
#                     os.remove(input_file)
#                     print(f"Удален временный файл: {input_file}")
#                 except:
#                     pass
            
#             print(f"PDF создан: {output_file}")
#             return output_file
            
#         except subprocess.TimeoutExpired:
#             raise RuntimeError("Таймаут при конвертации с LibreOffice (60 сек)")
#         except subprocess.CalledProcessError as e:
#             raise RuntimeError(f"LibreOffice завершился с ошибкой {e.returncode}: {e.stderr}")
#         except Exception as e:
#             raise RuntimeError(f"Ошибка конвертации: {str(e)}")

