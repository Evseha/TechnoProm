# checkpoint_manager.py

import os

class CheckpointManager:
    """
    Класс для управления сохранением и чтением прогресса обработки.
    """
    def __init__(self, filename: str):
        self.filename = filename

    def read_progress(self) -> int:
        """
        Читает из файла контрольной точки индекс строки, с которой нужно продолжить.
        """
        if os.path.exists(self.filename):
            try:
                with open(self.filename, 'r', encoding='utf-8') as f:
                    last_processed_line_index = int(f.read().strip())
                    return last_processed_line_index
            except ValueError:
                return 0 # Если файл поврежден, начинаем с начала
            except Exception as e:
                # В случае других ошибок чтения файла контрольной точки
                return 0
        return 0

    def write_progress(self, line_index: int):
        """
        Записывает в файл контрольной точки индекс строки, с которой нужно продолжить.
        """
        try:
            with open(self.filename, 'w', encoding='utf-8') as f:
                f.write(str(line_index))
        except Exception as e:
            # Можно логировать эту ошибку, но не прерывать выполнение
            pass

    def clear_progress(self):
        """
        Удаляет файл контрольной точки.
        """
        if os.path.exists(self.filename):
            try:
                os.remove(self.filename)
            except Exception as e:
                # Можно логировать эту ошибку
                pass