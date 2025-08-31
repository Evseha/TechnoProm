# src/file_extractor.py ## Заглушка для класса (Лесков Е.)

import json

from typing import Dict
from .config_ import AppConfig
from .app_logger_ import AppLogger

class FileExtractor:
    """
    Заглушка для сервиса извлечения позиций из файлов.
    Вместо реального парсинга PDF/XLS, он просто читает
    готовый JSON-файл для имитации результата.
    """
    
    def __init__(self, config: AppConfig, logger: AppLogger, db: Dict):
        self.config = config
        self.logger = logger
        # Мы не используем db здесь, но принимаем для единообразия

        # Путь к тестовому JSON-файлу, который имитирует вывод парсера
        # Этот путь должен быть в config_.py
        self.mock_input_path = self.config.INITIAL_INPUT_JSON_FILE

    def extract_positions(self, filepath: str) -> list[dict]:
        """
        Имитирует извлечение позиций.
        Игнорирует `filepath`, читает заранее подготовленный файл.
        """        
        self.logger.info(f"FileExtractor (ЗАГЛУШКА): Имитация обработки файла {filepath}.")
        self.logger.info(f"Чтение тестовых данных из {self.mock_input_path}.")
        
        try:
            with open(self.mock_input_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.logger.info(f"Успешно загружено {len(data)} позиций из файла-заглушки.")
            return data
        except FileNotFoundError:
            self.logger.error(f"Файл-заглушка не найден по пути: {self.mock_input_path}")
            return []
        except Exception as e:
            self.logger.error(f"Ошибка при чтении файла-заглушки: {e}")
            return []