# main_extractor.py

import asyncio
import os
import sys

# Импорт всех наших модулей
from config import AppConfig
from app_logger import AppLogger
from checkpoint_manager import CheckpointManager
from json_validator import JsonValidator
from price_data_reader import PriceDataReader
from json_batch_writer import JsonBatchWriter
from gemini_processor_batch import GeminiTextProcessor
from excel_exporter import ExcelExporter # НОВОЕ: Импорт ExcelExporter

class PriceExtractorOrchestrator:
    def __init__(self):
        self.config = AppConfig()
        
        # Инициализация менеджера контрольных точек перед чтением
        self.checkpoint_manager = CheckpointManager(self.config.CHECKPOINT_FILE)
        self.start_line_index = self.checkpoint_manager.read_progress()

        # Инициализация логгера (режим 'a' если возобновление, 'w' если новая обработка)
        self.logger = AppLogger(self.config.LOG_FILE, is_resume=(self.start_line_index != 0))

        self.data_reader = PriceDataReader(
            filepath=self.config.PRICE_SOURCE_FILE,
            batch_size=self.config.BATCH_SIZE,
            encoding='utf-16' # Сохраняем кодировку из оригинального Price.txt
        )
        self.json_validator = JsonValidator(self.config.EXPECTED_JSON_KEYS)
        self.json_writer = JsonBatchWriter(self.config.PROCESSING_OUTPUT_FILE)
        self.excel_exporter = ExcelExporter() # НОВОЕ: Инициализация ExcelExporter
        
        # Статистика
        self.total_processed_batches = 0
        self.successful_batches = 0
        self.failed_batches = 0
        self.total_api_requests = 0

    async def run(self):
        """Основной метод оркестратора для запуска процесса извлечения."""
        self.logger.info("Запуск скрипта-конвертера...")

        total_lines = 0 
        try:
            total_lines = self.data_reader.get_total_lines()
            self.logger.info(f"Всего строк в '{self.config.PRICE_SOURCE_FILE}': {total_lines}")
        except Exception as e:
            self.logger.critical(f"Ошибка при подсчете строк в '{self.config.PRICE_SOURCE_FILE}': {e}")
            return

        # Проверка, требуется ли фактическая обработка
        processing_needed = self.start_line_index < total_lines

        if not processing_needed:
            self.logger.info(f"Согласно контрольной точке ({self.start_line_index}), все строки ({total_lines}) из '{self.config.PRICE_SOURCE_FILE}' уже были обработаны.")
            self.logger.info(f"Проверка и завершение файла '{self.config.PROCESSING_OUTPUT_FILE}'...")
            await self.json_writer.initialize(self.start_line_index)
            # Если обработка уже полностью завершена, передаем True
            await self.json_writer.finalize(is_full_file_processed=True)
            self.checkpoint_manager.clear_progress()
            self.logger.info(f"Файл '{self.config.CHECKPOINT_FILE}' удален, так как обработка полностью завершена.")
            self.logger.info("Обработка завершена.")
            
            # НОВОЕ: Если обработка завершена до запуска цикла, сразу экспортируем в Excel
            self.excel_exporter.export_dataframe_to_excel(
                filepath=self.config.PROCESSING_OUTPUT_FILE,
                output_excel_path=self.config.FINAL_EXCEL_OUTPUT_FILE
            )
            return

        self.logger.info(f"Начинаем/возобновляем обработку с {self.start_line_index} строки.")
        await self.json_writer.initialize(self.start_line_index)

        temp_input_file = self.config.PROCESSING_INPUT_FILE
        
        try:
            for start_of_batch_line_index, current_batch_lines in self.data_reader.generate_batches(self.start_line_index):
                current_batch_number = start_of_batch_line_index // self.config.BATCH_SIZE + 1
                end_of_batch_line_index = min(start_of_batch_line_index + len(current_batch_lines), total_lines) - 1

                self.logger.info(f"\nОбработка пачки {current_batch_number} (строки {start_of_batch_line_index} - {end_of_batch_line_index} из {total_lines})...")
                
                batch_processed_successfully = False
                batch_retries_count = 0

                while batch_retries_count < self.config.MAX_BATCH_RETRIES:
                    processor = None
                    try:
                        self.total_api_requests += 1
                        if batch_retries_count > 0: 
                            self.logger.info(f"Переинициализация GeminiTextProcessor для попытки {batch_retries_count + 1}...")
                        
                        processor = GeminiTextProcessor(
                            api_key_env_var=self.config.GEMINI_API_KEY_ENV_VAR,
                            instructions_file=self.config.INSTRUCTIONS_FILE,
                            data_file=self.config.DATA_FILE,
                            model_name=self.config.GEMINI_MODEL_NAME,
                            generation_config=self.config.GEMINI_GENERATION_CONFIG
                        )
                        if os.path.exists(self.config.DATA_FILE):
                            self.logger.info(f"Подготовка данных: Файл '{self.config.DATA_FILE}' будет загружен в File API для этой попытки.")
                        
                        with open(temp_input_file, 'w', encoding='utf-8') as f:
                            f.writelines(current_batch_lines)
                        
                        self.logger.info(f"Отправка данных из '{temp_input_file}' на анализ. Попытка {batch_retries_count + 1}/{self.config.MAX_BATCH_RETRIES}. Ожидайте...")
                        
                        batch_json_content = await processor.process_text_from_file(temp_input_file)
                        
                        self.logger.info(f"Проведение валидации JSON-вывода для пачки {current_batch_number}...")
                        is_valid_output, validation_message = self.json_validator.validate_batch_json_output(batch_json_content)

                        if not is_valid_output:
                            raise ValueError(f"Вывод модели не соответствует ожидаемому JSON-формату: {validation_message}")
                        
                        await self.json_writer.write_batch_content(batch_json_content)

                        self.logger.info(f"Пачка {current_batch_number} успешно обработана и добавлена в '{self.config.PROCESSING_OUTPUT_FILE}'.")
                        
                        next_start_line_index = start_of_batch_line_index + len(current_batch_lines)
                        self.checkpoint_manager.write_progress(next_start_line_index)
                        self.logger.info(f"Прогресс сохранен: следующая пачка начнется с {next_start_line_index} строки.")
                        
                        batch_processed_successfully = True
                        self.successful_batches += 1
                        break

                    except Exception as e:
                        batch_retries_count += 1
                        batch_error_description = str(e).split('\n')[0]
                        self.logger.error(f"Ошибка при обработке/валидации пачки {current_batch_number} (попытка {batch_retries_count}/{self.config.MAX_BATCH_RETRIES}): {batch_error_description}")
                        if batch_retries_count < self.config.MAX_BATCH_RETRIES:
                            self.logger.info(f"Повторная попытка обработки пачки {current_batch_number} через {self.config.BATCH_RETRY_DELAY_SECONDS} секунд...")
                            await asyncio.sleep(self.config.BATCH_RETRY_DELAY_SECONDS)
                        else:
                            self.logger.critical(f"\nВсе {self.config.MAX_BATCH_RETRIES} попыток для пачки {current_batch_number} провалились.")
                            self.logger.critical(f"Обработка остановлена. При следующем запуске скрипт возобновит работу с этой пачки (строка {start_of_batch_line_index}).")
                            self.failed_batches += 1
                            raise

                status = "УСПЕШНО" if batch_processed_successfully else "НЕУДАЧНО"
                self.logger.info(f"Итог пачки {current_batch_number}: Строки {start_of_batch_line_index}-{end_of_batch_line_index}. Результат: {status}. Попыток: {batch_retries_count + 1}. Ошибка: {batch_error_description if not batch_processed_successfully else 'Нет'}")
                print()
                
                self.total_processed_batches += 1

        except Exception as e:
            self.logger.critical(f"Произошла критическая ошибка в основном цикле обработки: {e}. Процесс остановлен.")
        finally:
            self.logger.info("\n--- Завершение обработки ---")
            
            current_progress_in_checkpoint = self.checkpoint_manager.read_progress()
            is_full_file_processed_for_finalize = (self.failed_batches == 0) and (current_progress_in_checkpoint >= total_lines)

            await self.json_writer.finalize(is_full_file_processed=is_full_file_processed_for_finalize)
            
            if is_full_file_processed_for_finalize:
                self.checkpoint_manager.clear_progress()
                self.logger.info(f"Файл '{self.config.CHECKPOINT_FILE}' удален, так как обработка полностью завершена.")
                
                # НОВОЕ: Если обработка полностью завершена, экспортируем в Excel
                self.excel_exporter.export_dataframe_to_excel(
                    filepath=self.config.PROCESSING_OUTPUT_FILE,
                    output_excel_path=self.config.FINAL_EXCEL_OUTPUT_FILE
                )
            
            self.logger.info(f"\n--- Общий итог по обработке документа ---")
            self.logger.info(f"Всего строк в Price.txt: {total_lines if 'total_lines' in locals() else 'Неизвестно (ошибка на старте)'}")
            self.logger.info(f"Всего обработано пачек: {self.total_processed_batches}")
            self.logger.info(f"Успешно обработано пачек: {self.successful_batches}")
            self.logger.info(f"Количество сбоев пачек (после всех попыток): {self.failed_batches}")
            self.logger.info(f"Общее количество попыток API-запросов: {self.total_api_requests}")
            self.logger.info("--- Конец лога ---")

            if os.path.exists(temp_input_file):
                os.remove(temp_input_file)
                self.logger.info(f"Временный файл '{temp_input_file}' удален.")


if __name__ == "__main__":
    asyncio.run(PriceExtractorOrchestrator().run())