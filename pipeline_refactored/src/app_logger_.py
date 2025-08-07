# src/app_logger.py

import logging
import datetime
import sys

class AppLogger:
    """
    Класс для централизованного логирования сообщений в консоль и файл.
    """
    def __init__(self, log_file_path: str, is_resume: bool = False):
        self.log_file_path = log_file_path
        self.logger = logging.getLogger('PriceExtractorLogger')
        self.logger.setLevel(logging.INFO)

        # Удаляем существующие обработчики, чтобы избежать дублирования
        if self.logger.hasHandlers():
            self.logger.handlers.clear()

        # Форматтер для сообщений
        formatter = logging.Formatter('[%(asctime)s] %(message)s', datefmt="%Y-%m-%d %H:%M:%S")

        # Обработчик для консоли
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

        # Обработчик для файла
        # 'a' для добавления в режиме возобновления, 'w' для новой обработки
        file_mode = 'a' if is_resume else 'w'
        file_handler = logging.FileHandler(log_file_path, mode=file_mode, encoding='utf-8')
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

        if not is_resume:
            self.info("--- Начало новой обработки ---")
            self.info(f"Лог-файл '{self.log_file_path}' был {'перезаписан' if file_mode == 'w' else 'дополнен'}.")
        else:
            self.info("--- Возобновление обработки ---")


    def info(self, message: str):
        """Логирует информационное сообщение."""
        self.logger.info(message)

    def warning(self, message: str):
        """Логирует предупреждение."""
        self.logger.warning(f"ПРЕДУПРЕЖДЕНИЕ: {message}")

    def error(self, message: str):
        """Логирует сообщение об ошибке."""
        self.logger.error(f"ОШИБКА: {message}")

    def critical(self, message: str):
        """Логирует критическое сообщение."""
        self.logger.critical(f"КРИТИЧЕСКАЯ ОШИБКА: {message}")