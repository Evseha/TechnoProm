# src/app_logger_.py

from pathlib import Path
import logging
import datetime
import sys
import os

class AppLogger:
    """
    Класс для централизованного логирования сообщений в консоль и файл.
    """
    def __init__(self, log_file_path: Path, is_resume: bool = False):
        log_dir = os.path.dirname(log_file_path)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)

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


    def info(self, message: str, **kwargs):
        """Логирует информационное сообщение."""
        self.logger.info(message, **kwargs)

    def warning(self, message: str, **kwargs):
        """Логирует предупреждение."""
        formatted_message = f"ПРЕДУПРЕЖДЕНИЕ: {message}"
        self.logger.warning(formatted_message, **kwargs)

    def error(self, message: str, **kwargs):
        """Логирует сообщение об ошибке."""
        formatted_message = f"ОШИБКА: {message}"
        self.logger.error(formatted_message, **kwargs)

    def critical(self, message: str, **kwargs):
        """Логирует критическое сообщение."""
        formatted_message = f"КРИТИЧЕСКАЯ ОШИБКА: {message}"
        self.logger.critical(formatted_message, **kwargs)