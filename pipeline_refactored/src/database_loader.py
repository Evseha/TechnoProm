# src/database_loader.py
      
import json
import pandas as pd
import spacy
from pathlib import Path

from .config_ import AppConfig
from .app_logger_ import AppLogger

class DatabaseLoader:
    """
    Сервис для единовременной предзагрузки всех статичных данных.
    
    Инкапсулирует логику чтения всех необходимых файлов (БД товаров,
    комплекты, таблицы сопоставлений) при старте приложения.
    
    Результатом работы является единый словарь `db`, который передается
    в другие сервисы, обеспечивая им доступ к данным без повторного
    обращения к диску.
    """
    def __init__(self, config: AppConfig, logger: AppLogger):
        self.config = config
        self.logger = logger
        
        # Для базы данных
        self.output_json_path = self.config.FULL_DATASET_JSON_FILEPATH
        # Для файла комплектов
        self.kits_json_path = self.config.KITS_JSON_FILE
        # Для файла соответствия Остек-Конкурент
        self.matching_excel_path = self.config.MATCHING_EXCEL_FILE
        self.excel_file_sheet_name = self.config.MATCHING_EXCEL_SHEET_NAME
        self.excel_file_column_name = self.config.MATCHING_EXCEL_COLUMN_NAME
        # Добавляем пути к инструкциям Агентов 1-3
        self.instructions_path_1 = self.config.INSTRUCTIONS_MODEL_1
        self.instructions_path_2 = self.config.INSTRUCTIONS_MODEL_2
        self.instructions_path_3 = self.config.INSTRUCTIONS_MODEL_3
        # Для NER-модели
        self.ner_model_name = self.config.NER_MODEL_NAME

    ##################################################################################################
    def load_all(self) -> dict:
        """Главный метод: загружает все данные и возвращает их в словаре."""
        self.logger.info("Начало загрузки всех статичных баз данных...")

        # Шаг 1: Читаем output.json один раз
        self.logger.info(f"Путь к БД: {self.output_json_path}")
        output_data_list = self._load_json_file(self.output_json_path)

        # Шаг 2: Создаем все нужные структуры и собираем в словарь `db`
        db = {
            'df_full': self._create_main_df(output_data_list),                  ## output.json                  == Основная база продуктов в виде DataFrame
            'article_to_name_map': self._create_article_map(output_data_list),  ## output.json                  == Словарь "артикул -> наименование" для KitProcessor
            'kits_data': self._load_json_file(self.kits_json_path),             ## kits.json                    == Данные о комплектах
            'matching_df': self._load_excel_file(),                             ## ostec_matching_table.xlsx    == Таблица сопоставлений "конкурент-OSTEC"
            'instruction_1': self._load_text_file(self.instructions_path_1),    ## Инструкции для АГЕНТа 1
            'instruction_2': self._load_text_file(self.instructions_path_2),    ## Инструкции для АГЕНТа 2
            'instruction_3': self._load_text_file(self.instructions_path_3),    ## Инструкции для АГЕНТа 3
            'ner_model': self._load_ner_model()                                 ## spacy model                  == Модель для извлечения артикулов
        }
        self.logger.info("Все статичные базы данных успешно загружены.")
        return db

    ##################################################################################################
    def _load_json_file(self, filepath: Path) -> list:
        """Вспомогательный метод для безопасного чтения JSON-файла."""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            self.logger.error(f"Файл данных не найден: {filepath}. Возвращен пустой список.")
            return []
        except json.JSONDecodeError:
            self.logger.error(f"Ошибка: Не удалось прочитать JSON-файл '{filepath}'. Проверьте его формат.")
            return []
        except Exception as e:
            self.logger.error(f"Ошибка при чтении JSON из {filepath}: {e}. Возвращен пустой список.")
            return []

    ##################################################################################################
    def _create_main_df(self, data_list: list) -> pd.DataFrame:
        """Создает DataFrame из списка словарей."""
        if not data_list:
            self.logger.critical("Список данных для создания main_df пуст.")
            raise ValueError("Не удалось загрузить данные для основной базы (main_df).")
        return pd.DataFrame(data_list)

    ##################################################################################################
    def _create_article_map(self, data_list: list) -> dict:
        """Создает словарь 'артикул -> имя' из списка словарей."""
        self.logger.info("Создание карты 'артикул -> наименование'...")        
        article_map = {}
        if not data_list:
            self.logger.warning("Список данных для создания карты артикулов пуст.")
            return article_map
        
        for item in data_list:
            # Проверяем, что item - это словарь и в нем есть нужные ключи
            if isinstance(item, dict):
                article = item.get("артикул товара")
                name = item.get("наименование товара")
                if article and name:
                    article_map[article] = name
            else:
                self.logger.warning(f"Обнаружен некорректный элемент в output.json (не словарь): {item}")

        self.logger.info(f"Карта артикулов успешно создана, {len(article_map)} записей.")        
        return article_map

    ##################################################################################################
    def _load_excel_file(self) -> pd.DataFrame:  ## Взят из # initial_handler.py
        """
        Безопасно загружает Excel-файл с сопоставлениями артикулов.

        Returns:
            pd.DataFrame: Загруженный DataFrame или пустой DataFrame в случае любой ошибки.
        """        
        try:
            # Загрузка Эксель файла в DataFrame
            df = pd.read_excel(self.matching_excel_path, sheet_name=self.excel_file_sheet_name)

            # Проверяем существование колонки
            if self.excel_file_column_name not in df.columns:
                self.logger.error(f"Ошибка: Колонка '{self.excel_file_column_name}' не найдена на листе '{self.excel_file_sheet_name}'. Возможные колонки: {list(self.df.columns)}")
                return pd.DataFrame()
            else:
                self.logger.info(f"Файл '{self.matching_excel_path}' успешно загружен.")
                return df
        except FileNotFoundError:
            self.logger.error(f"Ошибка: Файл '{self.matching_excel_path}' не найден.")
            return pd.DataFrame()
        except Exception as e:
            self.logger.error(f"Произошла ошибка при загрузке или обработке '{self.matching_excel_path}':: {e}")
            return pd.DataFrame()
        
    ##################################################################################################
    def _load_text_file(self, filepath: Path) -> str:
        """Вспомогательный метод для безопасного чтения простого текстового файла."""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            self.logger.critical(f"КРИТИЧЕСКАЯ ОШИБКА: Файл инструкций не найден: {filepath}. Работа невозможна.")
            raise
        except Exception as e:
            self.logger.critical(f"КРИТИЧЕСКАЯ ОШИБКА при чтении файла инструкций {filepath}: {e}")
            raise

    ##################################################################################################
    def _load_ner_model(self):
        """Вспомогательный метод для безопасной загрузки NER-модели spacy."""
        self.logger.info(f"Загрузка NER-модели '{self.ner_model_name}'...")
        try:
            model = spacy.load(self.ner_model_name)
            self.logger.info(f"NER-модель '{self.ner_model_name}' успешно загружена.")
            return model
        except OSError:
            self.logger.critical(f"КРИТИЧЕСКАЯ ОШИБКА: NER-модель '{self.ner_model_name}' не найдена. Убедитесь, что она установлена. Работа невозможна.")
            raise
        except Exception as e:
            self.logger.critical(f"КРИТИЧЕСКАЯ ОШИБКА при загрузке NER-модели '{self.ner_model_name}': {e}")
            raise