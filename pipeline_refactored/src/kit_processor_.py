# src.kit_processor.py

import json
from typing import Dict, Any, List
from .config_ import AppConfig
from .app_logger_ import AppLogger

class KitProcessor:
    """
    Класс для обработки информации о комплектации товара по артикулу.
    Получает артикул от оркестратора и использует данные из kits.json и output.json.
    """
    def __init__(self, config: AppConfig, logger: AppLogger, db: Dict):
    #def __init__(self, config: AppConfig, logger: AppLogger, db: dict, kits_json_filepath: str = 'kits.json', output_json_filepath: str = 'output.json'):
        self.config = config
        self.logger = logger        
        
        # Получаем данные из уже загруженного словаря db
        self.kits_data = db.get('kits_data', [])
        self.article_to_name_map = db.get('article_to_name_map', {})
   
    def process_kit_by_article(self, target_article: str) -> list|str|None:
        """
        Находит элемент по Артикулу в kits.json и возвращает строку с содержимым его "Комплектации",
        включая порядковый номер каждого компонента и соответствующее наименование из output.json.
        Также включает "Наименование" основного изделия из kits.json.

        Args:
            target_article (str): Артикул, который нужно найти в kits.json.

        Returns:
            str: Форматированная строка с информацией о комплектации или сообщение об ошибке/отсутствии.
        """
        if not target_article or target_article.lower() == "n/a":
            self.logger.warning("Получен пустой или 'N/A' артикул для обработки комплектации. Пропускаем.")
            return "\n--- Информация о комплектации ---\nАртикул для комплектации не предоставлен.\n"

        self.logger.info(f"Начинаем обработку комплектации для артикула: '{target_article}'")
        output_buffer = []

        found_item = None
        for item in self.kits_data:
            if item.get('Артикул') == target_article:
                found_item = item
                break

        #output_buffer.append("\n--- Информация о комплектации ---\n")

        if found_item:
            self.logger.info(f"Элемент с Артикулом '{target_article}' найден в базе комплектов.")
            main_item_name = found_item.get('Наименование', 'Наименование не найдено')
            #output_buffer.append(f"Наименование изделия: {main_item_name}\n")
            output_buffer.append("\n--- Комплектация ---\n")
            print("")

            if 'Комплектация' in found_item and found_item['Комплектация']:
                for i, component in enumerate(found_item['Комплектация']):
                    if isinstance(component, list) and len(component) == 2:
                        component_article = component[0]
                        quantity = component[1]
                        component_name = self.article_to_name_map.get(component_article, "Наименование не найдено")
                        output_buffer.append(f"Артикул комплекта {i + 1}: {component_article}\n")
                        output_buffer.append(f"Наименование {i + 1}: {component_name}\n")
                        output_buffer.append(f"Количество: {quantity}\n")
                        output_buffer.append("\n")
                    else:
                        self.logger.warning(f"Предупреждение: Некорректный формат элемента комплектации: {component}")
                        output_buffer.append(f"Предупреждение: Некорректный формат элемента комплектации: {component}\n")
            else:
                self.logger.info("Графа 'Комплектация' отсутствует или пуста для данного элемента.")
                output_buffer.append("Графа 'Комплектация' отсутствует или пуста для данного элемента.\n")
        else:
            self.logger.info(f"Элемент с Артикулом '{target_article}' не найден в базе комплектов.\n")
            output_buffer.append(f"Элемент с Артикулом '{target_article}' не найден в базе комплектов.\n")
        
        return "".join(output_buffer)