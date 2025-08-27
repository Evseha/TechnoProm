# src/database_handler.py

import json

# Импорт необходимых классов
from .config_ import AppConfig
from .app_logger_ import AppLogger

class EmptyFileError(Exception):
    """Исключение, выбрасываемое, когда файл пуст."""
    pass

class DatabaseHandler:
    """
    Класс, отвечающий за все низкоуровневые операции
    с файлами проекта (чтение и запись).
    """
    def __init__(self, config: AppConfig, logger: AppLogger):
        self.config = config
        self.logger = logger
        self.input_text_filepath = self.config.PROCESSING_INPUT_FILE
        self.extracted_features_filepath = self.config.EXTRACTED_FEATURES
        self.result_output_filepath = self.config.RESULT_TXT

    def read_input_text(self) -> str:
        """Читает входной текст из файла input.txt."""
        try:
            with open(self.input_text_filepath, 'r', encoding='utf-8') as f:
                text = f.read()

                if not text.strip():
                    self.logger.critical(f"Входной текст пуст. Прерывание конвейера.")
                    raise EmptyFileError("Входной файл пуст.")
    
                self.logger.info(f"Входной текст успешно прочитан из '{self.input_text_filepath}'. Длина: {len(text)} символов.")
                return text
        except FileNotFoundError:
            self.logger.error(f"Файл '{self.input_text_filepath}' не найден.")
            raise
        except Exception as e:
            self.logger.error(f"Ошибка при чтении файла '{self.input_text_filepath}': {e}")
            raise

    def save_extracted_features(self, data: dict):
        """Сохраняет промежуточные извлеченные характеристики в extracted_features.json."""
        try:
            with open(self.extracted_features_filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            self.logger.info(f"Промежуточные извлеченные характеристики сохранены в '{self.extracted_features_filepath}'.")
        except Exception as e:
            self.logger.error(f"Ошибка при сохранении промежуточных характеристик в '{self.extracted_features_filepath}': {e}")

    def save_final_result(self, content: str): # ДОБАВЛЕНО
        """Сохраняет финальную строку в result.txt."""
        self.logger.info(f"Сохранение финального результата в: {self.result_output_filepath}")
        try:
            with open(self.result_output_filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            self.logger.info(f"Финальный результат успешно сохранен в {self.result_output_filepath}.")
        except Exception as e:
            self.logger.error(f"Ошибка при сохранении финального результата: {e}")