# price_data_reader.py

import os

class PriceDataReader:
    """
    Класс для чтения данных из исходного файла (Price.txt) и
    генерации пачек строк для обработки.
    """
    def __init__(self, filepath: str, batch_size: int, encoding: str = 'utf-16'):
        self.filepath = filepath
        self.batch_size = batch_size
        self.encoding = encoding
        self.total_lines = 0

    def get_total_lines(self) -> int:
        """Подсчитывает общее количество строк в файле."""
        if not os.path.exists(self.filepath):
            raise FileNotFoundError(f"Исходный файл '{self.filepath}' не найден.")
        try:
            with open(self.filepath, 'r', encoding=self.encoding) as f:
                for i, _ in enumerate(f):
                    pass
            self.total_lines = i + 1
            return self.total_lines
        except UnicodeError as e:
            raise UnicodeError(f"Ошибка кодировки при чтении файла '{self.filepath}': {e}. "
                               "Убедитесь, что указана правильная кодировка ('utf-16').")
        except Exception as e:
            raise IOError(f"Ошибка при чтении файла '{self.filepath}': {e}")

    def generate_batches(self, start_line_index: int = 0):
        """
        Генерирует пачки строк из исходного файла, начиная с указанного индекса.
        Каждая пачка - это список строк.
        """
        if self.total_lines == 0:
            try:
                self.get_total_lines()
            except Exception as e:
                raise e # Перебросить ошибку чтения файла

        if not os.path.exists(self.filepath):
            raise FileNotFoundError(f"Исходный файл '{self.filepath}' не найден.")

        current_line_index = 0
        current_batch = []
        
        try:
            with open(self.filepath, 'r', encoding=self.encoding) as f:
                for line in f:
                    if current_line_index >= start_line_index:
                        current_batch.append(line)
                        if len(current_batch) == self.batch_size:
                            yield current_line_index - self.batch_size + 1, current_batch
                            current_batch = []
                    current_line_index += 1
            
            # Отдаем оставшуюся (неполную) пачку, если она есть
            if current_batch:
                yield current_line_index - len(current_batch), current_batch

        except UnicodeError as e:
            raise UnicodeError(f"Ошибка кодировки при чтении файла '{self.filepath}': {e}. "
                               "Убедитесь, что указана правильная кодировка.")
        except Exception as e:
            raise IOError(f"Ошибка при чтении файла '{self.filepath}': {e}")