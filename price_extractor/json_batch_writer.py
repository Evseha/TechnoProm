# json_batch_writer.py

import os

class JsonBatchWriter:
    """
    Класс для записи JSON-объектов в выходной файл,
    формируя корректный JSON-массив.
    """
    def __init__(self, filepath: str):
        self.filepath = filepath
        self._file_handle = None
        # Флаг: был ли уже записан хотя бы один элемент в этом массиве (для управления запятыми)
        self._is_first_element_written = False 

    async def initialize(self, start_line_index: int):
        """
        Инициализирует файл для записи.
        Если start_line_index == 0, файл очищается и записывается '['.
        Иначе открывается для добавления.
        """
        #print(f"DEBUG: [initialize] Called with start_line_index: {start_line_index}")

        if start_line_index == 0:
            # Начинаем новый файл: очищаем и пишем открывающую скобку
            self._file_handle = open(self.filepath, 'w+', encoding='utf-8')
            self._file_handle.write("[\n")
            self._is_first_element_written = False
            #print("DEBUG: [initialize] New processing initiated. File opened in 'w+' mode, cleared, and '[' written.")
        else:
            # Режим возобновления.
            # Открываем файл для чтения и записи ('r+') и переходим в конец.
            # Никаких модификаций начальной или конечной скобки не делается.
            try:
                self._file_handle = open(self.filepath, 'r+', encoding='utf-8')
                self._file_handle.seek(0, os.SEEK_END)
                current_pos = self._file_handle.tell()
                #print(f"DEBUG: [initialize] Resuming processing. File opened in 'r+' mode. Current file size: {current_pos} bytes.")

                # Определяем, были ли уже записаны элементы, чтобы правильно управлять запятыми.
                # Если файл содержит только '[\n' или пуст (что не должно быть при resume),
                # то это первый элемент. В противном случае - нет.
                if current_pos <= 2: # Предполагаем, что '[\n' занимает 2-3 байта.
                    self._is_first_element_written = False
                    #print("DEBUG: [initialize] File seems to be empty or contains only '[\n'. _is_first_element_written = False.")
                else:
                    # Если файл не пуст, значит, элементы уже были записаны.
                    self._is_first_element_written = True
                    #print("DEBUG: [initialize] File contains existing content. _is_first_element_written = True.")

            except Exception as e:
                print(f"CRITICAL ERROR: [initialize] Unrecoverable error during file initialization for resume: {e}. Resetting state.")
                if self._file_handle:
                    self._file_handle.close()
                self._file_handle = None
                self._is_first_element_written = False
                raise # Перебрасываем, чтобы главная программа остановилась

    async def write_batch_content(self, json_content: str):
        """
        Записывает содержимое одной пачки (JSON-объекты) в файл.
        Управляет добавлением запятых.
        """
        if not self._file_handle:
            raise RuntimeError("JsonBatchWriter not initialized. Call .initialize() first.")
        
        if json_content.strip(): # Записываем только если есть фактическое содержимое
            if self._is_first_element_written:
                self._file_handle.write(",\n")
            
            self._file_handle.write(json_content)
            self._file_handle.flush() # Принудительная запись на диск
            self._is_first_element_written = True # Отмечаем, что элемент был записан


    async def finalize(self, is_full_file_processed: bool = False):
        """
        Завершает запись, добавляя закрывающую скобку и закрывая файл.
        Закрывающая скобка добавляется только один раз в конце обработки ВСЕГО файла.
        :param is_full_file_processed: Флаг, указывающий, что весь исходный файл был обработан.
                                       Только в этом случае добавляется закрывающая скобка.
        """
        if self._file_handle:
            try:
                self._file_handle.seek(0, os.SEEK_END) # Перемещаемся в конец файла
                
                #print(f"DEBUG: [finalize] Called. _is_first_element_written: {self._is_first_element_written}, is_full_file_processed: {is_full_file_processed}")

                # Новая логика: Закрывающая скобка добавляется ТОЛЬКО если is_full_file_processed = True.
                if is_full_file_processed:
                    # Читаем последние несколько символов, чтобы убедиться, что ] не была уже добавлена.
                    current_pos = self._file_handle.tell()
                    read_len = min(current_pos, 5) # Читаем последние 5 символов, чтобы найти ']'
                    self._file_handle.seek(max(0, current_pos - read_len), os.SEEK_SET)
                    last_content = self._file_handle.read().strip()
                    
                    if not last_content.endswith(']'):
                        if not self._is_first_element_written:
                            # Если не было записано ни одного элемента, но файл уже был открыт с '[',
                            # то нужно перейти в начало и записать "[]\n".
                            #print("DEBUG: [finalize] No elements written. Writing empty array '[]\\n'.")
                            self._file_handle.seek(0)
                            self._file_handle.truncate(0)
                            self._file_handle.write("[]\n")
                        else:
                            #print("DEBUG: [finalize] Elements were written and full file processed. Appending ']\\n'.")
                            self._file_handle.write("\n]\n")
                    #else:
                        #print("DEBUG: [finalize] ']' already present. Doing nothing.")
                #else:
                    #print("DEBUG: [finalize] Full file not processed. Skipping adding ']' to allow resumption.")

            except Exception as e:
                print(f"ERROR: [finalize] An error occurred during finalize: {e}") 
            finally:
                if self._file_handle:
                    self._file_handle.close()
                    self._file_handle = None