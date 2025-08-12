# src.kit_processor.py

from typing import Dict, List
from .config_ import AppConfig
from .app_logger_ import AppLogger

class KitProcessor:
    """
    Класс для обработки информации о комплектации товара по артикулу.
    Получает артикул от оркестратора и использует данные из kits.json и output.json.
    """
    def __init__(self, config: AppConfig, logger: AppLogger, db: Dict):
        self.config = config
        self.logger = logger        
        
        # Получаем данные из уже загруженного словаря db
        self.kits_data = db.get('kits_data', [])
        self.article_to_name_map = db.get('article_to_name_map', {})

    def process_batch(self, final_results: list[Dict]) -> List[Dict]:
        """
        Дополняет пакет обработанных позиций информацией о комплектации.
        
        Для каждого товара в списке находит его артикул и ищет соответствующий
        ему комплект. Результат добавляется в словарь товара под ключом 'комплектация'
        в виде структурированного списка словарей.
        """
        self.logger.info(f"Запущена пакетная обработка комплектов для {len(final_results)} позиций.")

        results_with_kits = []
        for result_item in final_results:
            if result_item and isinstance(result_item, dict):
                article = result_item.get("артикул товара")
                
                kit_info_list = []
                if article: #  Проверка на наличие артикула
                    # Вызываем рабочий метод, который вернет нам готовую строку
                    kit_info_list = self.process_kit_by_article(article)
                
                # Копируем исходный результат и добавляем в него новый ключ со строкой комплектации
                new_result_item = result_item.copy()
                new_result_item['комплектация'] = kit_info_list
                results_with_kits.append(new_result_item)
            else:
                # Если исходный элемент был None или не словарь, просто добавляем его как есть
                results_with_kits.append(result_item)
        
        self.logger.info("Пакетная обработка комплектов завершена.")
        return results_with_kits

    def process_kit_by_article(self, target_article: str) -> list:
        """
        Находит элемент по Артикулу в kits.json и возвращает строку с содержимым его "Комплектации",
        включая порядковый номер каждого компонента и соответствующее наименование из output.json.
        Также включает "Наименование" основного изделия из kits.json.

        Args:
            target_article (str): Артикул, который нужно найти в kits.json.

        Returns:
            list: Список словарей с информацией о комплектации.
        """
        if not target_article or target_article.lower() == "n/a":
            self.logger.warning("Получен пустой или 'N/A' артикул для обработки комплектации. Пропускаем.")
            return []
        
        self.logger.info(f"Начинаем обработку комплектации для артикула: '{target_article}'")

        found_item = None
        for item in self.kits_data:
            if item.get('Артикул') == target_article:
                found_item = item
                break

        kit_components = [] ## ДОБАВЛЕНО
        if found_item:
            self.logger.info(f"Элемент с Артикулом '{target_article}' найден в базе комплектов.")

            if 'Комплектация' in found_item and found_item['Комплектация']:
                for i, component in enumerate(found_item['Комплектация']):
                    if isinstance(component, list) and len(component) == 2:
                        component_article = component[0]
                        quantity = component[1]
                        component_name = self.article_to_name_map.get(component_article, "Наименование не найдено")
                        kit_components.append({
                            "артикул_компонента": component_article,
                            "наименование_компонента": component_name,
                            "количество": quantity
                        })
                    else:
                        self.logger.warning(f"Предупреждение: Некорректный формат элемента комплектации: {component}")
            else:
                self.logger.info("Графа 'Комплектация' отсутствует или пуста для данного элемента.")
        else:
            self.logger.info(f"Элемент с Артикулом '{target_article}' не найден в базе комплектов.\n")
        
        return kit_components