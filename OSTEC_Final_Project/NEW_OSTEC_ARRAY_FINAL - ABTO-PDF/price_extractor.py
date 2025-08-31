# price_extractor.py
"""
Модуль PriceExtractor - основной класс для обработки прайс-листов.

Этот модуль объединяет всю логику обработки прайс-листов в едином классе,
включая чтение файлов, обработку через Gemini API, валидацию JSON и экспорт в Excel.
"""

import asyncio
import os
import sys
import logging
import datetime
import json
import pandas as pd
import google.generativeai as genai  # type: ignore
from dotenv import load_dotenv # type: ignore
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment, Font, Border, Side
from typing import Optional, Tuple, Set

from mapper.src.app_logger_ import AppLogger


class PriceExtractor:
    """
    Основной класс для обработки прайс-листов из текстовых файлов в Excel.
    
    Включает в себя:
    - Чтение и обработку текстовых файлов
    - Интеграцию с Gemini API для анализа данных
    - Валидацию JSON выходных данных
    - Экспорт результатов в Excel
    - Логирование всех операций
    - Систему checkpoint'ов для восстановления при сбоях
    
    Точки расширения:
    - save_to_db() - для интеграции с базами данных
    - Возможность интеграции с Gradio через методы load_txt(), process(), export_xlsx()
    - Настройка параметров через конфигурацию
    """
    
    # Встроенные инструкции для Gemini (содержимое instructions.txt)
    INSTRUCTIONS = """#Инструкция для LLM модели:

#1. Роль и основная задача. Ты являешься профессиональным помощником специалиста производственного предприятия, которое выпускает различные кабеленесущие конструкции и сопутствующие товары к ним. Твоя основная задача — эффективная обработка входящей информации и качественное выявление всех сущностей, содержащихся в подаваемой тебе информации, а также определение их характеристик.

#2. #Последовательность действий при обработке принимаемой на вход информации. При обработке и анализе подаваемой на вход информации тебе обязательно нужно выполнять следующие действия:
   ##2.1. Прием и обработка информации: Принять и обработать информацию (к примеру, заявку от заказчика) с описанием необходимых к поставке товаров. Информация может быть в совершенно разных вариантах и видах (текстовое описание, таблица и т.д.).

   ##2.2. Четко определить тип изделия в принятой информации, исходя из данных в его названии, артикуле или описании.
	Изделия могут относиться к следующим типам:
	1. Адаптер
	2. Анкер
	3. Анкер-болт
	4. Блок
	5. Болт
	6. Ввод трассы
	7. Винт
	8. Вставка
	9. Гайка
	10. Герметик
	11. Держатель
	12. Дюбель-гвоздь
	13. Забивная головка
	14. Заглушка
	15. Заглушка-редукция
	16. Зажим
	17. Зажим-фиксатор
	18. Колпачок
	19. Компенсатор
	20. Комплект
	21. Консоль
	22. Короб
	23. Коробка
	24. Корпус
	25. Краска
	26. Крепеж
	27. Крепление
	28. Кронштейн
	29. Крышка
	30. Крышка-ответвитель
	31. Крюк
	32. Кусачки
	33. Лента
	34. Линия
	35. Лоток
	36. Мачта
	37. Молниеприемник
	38. Напольный лючок
	39. Наконечник
	40. Обойма
	41. Ограничитель
	42. Опора
	43. Основание
	44. Ответвитель
	45. Панель
	46. Пена
	47. Перегородка
	48. Переход
	49. Переходник
	50. Пистолет
	51. Планка
	52. Пластина
	53. Пластины
	54. Плата
	55. Плита
	56. Площадка подвеса
	57. Покрытие
	58. Подвес
	59. Подушка противопожарная
	60. Поворот
	61. Пояс огнестойкий
	62. Прижим
	63. Проводник
	64. Проходка
	65. Протектор
	66. Профиль
	67. Прокладка
	68. Разветвитель
	69. Распорка
	70. Рым-болт
	71. Рым-гайка
	72. С-Подвес
	73. Секция
	74. Система
	75. Скоба
	76. Скотч
	77. Соединитель
	78. Спуск
	79. Стержень заземления
	80. Стойка
	81. Струбцина
	82. Суппорт
	83. Т-отвод
	84. Токоотвод
	85. Точка заземления
	86. Треножный штатив
	87. Тройник
	88. Трос
	89. Угол
	90. Уголок
	91. Укосина
	92. Уплотнитель
	93. Фиксатор
	94. Хомут
	95. Цепь
	96. Шайба
	97. Шина
	98. Шпилька
	99. Штанга
	100. Экран теплоизолирующий

   ##2.3. Структурирование потребности: Четко пойми и структурируй подаваемую информацию. В зависимости от содержания подаваемой информации, имеющиеся в данной информации сущности и их характеристики могут отличаться. Твоя задача — выделить все релевантные данные. Выдели из информации все имеющиеся сущности, а также их характеристики со значениями. Вывод найденной информации для каждого товара по сущностям и их характеристикам обязательно должен быть осуществлен СТРОГО в следующем виде (ничего не удаляй, не меняй название и не заменяй, даже если у товара этой характеристики нет):
	*артикул товара (тут нужно писать именно артикул товара, а не его товарный код. Это запись, к примеру вида, ЛНМЗТ-50х50х3000-0,55-СЦ, БМ-6х20.58-ГОСТ-ЭЦ и т.д. Если артикул не указан, пиши "null".) 
	*тип изделия (тут нужно писать к какому типу изделия относится товар по своему назначению. Тип изделия присваивай строго из списка стандартных типов, указанных выше в пункте 2.2.
	*наименование товара (тут нужно писать полное название товара, исходя из имеющейся информации, ничего нельзя удалять)
	*единицы измерения (Определяй на основании входной информации, например: "м", "шт", "компл". Если не указаны, ищи по типу изделия: для лотков/крышек - "мм", для фасонных секций/аксессуаров/крепежа - "шт" или "компл". Если невозможно определить, пиши "null".)
	*ширина (** ВАЖНО!!! Если в названии или артикуле товара присутствуют несколько значений именно ширины (как, к примеру, в Переходах), ОБЯЗАТЕЛЬНО преобразуй их в числовой список (итоговая переменная НЕ ДОЛЖНА БЫТЬ СТРОКОЙ!), разделяя значения запятыми и пробелом, и записывай в эту ячейку**)
	*высота (**Если в названии или артикуле товара присутствуют несколько значений именно высоты (как, к примеру, в Держателях и Опорах), разделенные любым способом (дефисами, знаком х, запятой и т.д.) (например, "35, 60, 85, 110"), ОБЯЗАТЕЛЬНО преобразуй их в формат числового списка "35, 60, 85, 110", разделяя значения запятыми и пробелом, и записывай в эту ячейку**)
	*длина (тут нужно писать извлеченные данные, относящиеся именно к длине. **КРИТИЧЕСКИ ВАЖНО: Если название сущности распознается как 'Dлина' (с латинской 'D'), то всегда преобразуй ключ поля в 'Длина' (с кириллической 'Д') и записывай извлеченные данные длины именно сюда. Это правило приоритетно над любыми другими.**)
	*толщина
	*радиус
	*диаметр
	*размер резьбы (тут пиши размер резьбы, к примеру М8)
	*угол поворота
	*минимальная ширина (тут указывай минимальное значение ширины, только если в названии или артикуле присутствует диапазон знвчений, к примеру 15-30 мм, указывай 15)
	*максимальная ширина (тут указывай максимальное значение ширины, только если в названии или артикуле присутствует диапазон знвчений, к примеру 15-30 мм, указывай 30)
	*перфорация (Заполняй это поле строго: "Да", если перфорация явно указана или подразумевается (например, для перфорированных лотков, тип артикула ЛПМЗТ). "Нет", если перфорация явно отсутствует или не применима к данному типу изделия (например, для неперфорированных лотков - тип артикула ЛНМЗТ, крышек, хомутов, заглушек). Если информация о перфорации отсутствует и ее нельзя однозначно определить, тогда пиши null.)
	*тип покрытия/материал
	*ГОСТ
	*применимость / совместимость (В это поле *обязательно* включай всю информацию из наименования или описания товара, которая указывает, для каких товаров и/или их размеров данная позиция применима, например: "для лотков высотой 50, 80, 100 мм", "к углу плоскому плавному 90 град. к лотку 100", "для крышки двускатной для лотка 400 мм".)
	*прочие характеристики (В это поле *обязательно* включай *всю без исключения* прочую релевантную информацию, извлеченную из наименования или описания товара, которая не подходит под другие специфические характеристики. Например: "количество в упаковке", "под заземление", "универсальный", "поворотный", "для тяжелых нагрузок", "для двускатной крышки лотка" и т.д. Если такой информации нет, оставляй null.)
 	
	**ВАЖНО: Все числовые характеристики (ширина, высота, длина, толщина, радиус, диаметр, угол поворота и др. числовые характеристики) должны быть выведены как ЧИСЛА (целые или десятичные, используя точку как разделитель, например, 0.55), а не строки, и ВСЕГДА в МИЛЛИМЕТРАХ, если иное не указано для конкретного поля. Выполняй конвертацию из других единиц (например, метров в миллиметры), если это требуется (1 метр = 1000 миллиметров).**
	**КРИТИЧЕСКИ ВАЖНО! При выводе JSON-структуры все ключи полей (названия характеристик) в блоке "Технические характеристики" ДОЛЖНЫ СТРОГО соответствовать кириллическим названиям из шаблона, даже если во входных данных они указаны с использованием латинских букв (например, 'Dлина' -> 'Длина', 'Cендзимир' -> 'Сендзимир'). Тебе СТРОГО ЗАПРЕЩАЕТСЯ создавать какие-либо новые поля или использовать латинские буквы в названиях полей, если для них есть кириллический аналог в предоставленном шаблоне.**
   
   ##2.4. Сущности и их характеристики ты должен извлекать из подаваемой информации. **ОБЯЗАТЕЛЬНО АНАЛИЗИРУЙ КАК ПОЛНОЕ НАИМЕНОВАНИЕ ТОВАРА, ТАК И ЕГО АРТИКУЛ (если присутствует), а также описание, если таковое имеется.** Артикулы состоят из нескольких элементов, и **именно структура артикула является приоритетным источником для определения основных характеристик, таких как тип изделия, ширина, высота, длина, толщина, радиус, угол поворота, диаметр и тип покрытия/материал.** Структура артикула для различных типов изделий приведена в примерах ниже.
    Вот примеры информации (на базе артикулов) и характеристик: 
	1. ЛНМЗТ-100х50х2500-0,55-ГЦ. Здесь ЛНМЗТ - тип изделия, 100 - ширина, 50 - высота, 2500 - длина, 0,55 - толщина, ГЦ - тип покрытия/материал;
	2. КЛЗТ-200х3000-0,6-СЦ. Здесь КЛЗТ - тип изделия, 200 - ширина, 3000 - длина, 0,6 - толщина, СЦ - тип покрытия/материал;
	3. УПТП45-100х50-0,7-R100-СЦ. Здесь УПТП45 - тип изделия, 100 - ширина присоединяемого лотка, 50 - высота присоединяемого лотка, 0,7 - толщина, R100 - Радиус поворота, СЦ - тип покрытия/материал;
	4. КУПТП45-100-0,7-R100-СЦ. Здесь КУПТП45 - тип изделия, 100 - ширина присоединяемого лотка, 0,7 - толщина, R100 - радиус поворота, СЦ - тип покрытия/материал;
	5. ЗРП-300х85-1,5-ГЦ. Здесь ЗРП - Тип изделия, 300 - ширина присоединяемого лотка, 85 - высота присоединяемого лотка, 1,5 -толщина, ГЦ - тип покрытия/материал;
	6. ПЛПТ-80х3000-1,0-ГЦ. Здесь ПЛПТ - тип изделия, 80 - высота присоединяемого лотка, 3000 - длина, 1,0 - толщина, ГЦ - тип покрытия/материал;
	7. ПР-100-1,0-СЦ. Здесь ПР - тип изделия, 100 - ширина присоединяемого лотка, 1,0 - толщина, СЦ - тип покрытия/материал;
	8. ППЦ-100х50х50-0,7-СЦ. Здесь ППЦ - тип изделия, 100 - ширина входящего лотка, 50 - ширина выходящего лотка, 50 - высота соединяемых лотков, 0,7 - толщина, СЦ - тип покрытия/материал;
	9. КРПЦ-100х50-0,7-СЦ. Здесь КРПЦ - тип изделия, 100 - ширина входящего лотка, 50 - ширина выходящего лотка, 0,7 - толщина, СЦ - тип покрытия/материал;
	10. ДК-50-80-100-2,0-ГЦ. Здесь ДК - тип изделия, 50-80-100 - высоты совместимых лотков, 2,0 - толщина, ГЦ - тип покрытия/материал;
	11. СПТ1-400-2,0-СЦ. Здесь СПТ1 - тип изделия, 400 - длина, 2,0 - толщина, СЦ - тип покрытия/материал;
	12. КПН1-100-1,2-СЦ. Здесь КПН1 - тип изделия, 100 - максимальная ширина устанавливаемого лотка, 1,2 - толщина, СЦ - тип покрытия/материал;
	13. КПП-12М8-1,5-СЦ. Здесь КПП - тип изделия, 12М8 - высота крепления и размер крепежного отверстия, 1,5 - толщина, СЦ - тип покрытия/материал;
	14. РКПН-400-600-3,0-ГЦ. Здесь РКПН - тип изделия, 400 - минимальная ширина совместимой консоли, 600 - максимальная ширина совместимой консоли, 3,0 - толщина, ГЦ - тип покрытия/материал;
	15.УМ-2,0-СЦ. Здесь УМ - тип изделия, 2,0 - толщина, СЦ - тип покрытия/материал;

Условные обозначения Типа покрытия/Материала:
	*СЦ - предварительное оцинкование по методу Сендзимира
	*ЭЦ - электрохимическое оцинкование
	*ГЦ - горячее цинкование погружением
	*Н - нержавеющая сталь
	*О - оцинкованные изделия с последующей окраской эмалью
	*Т - термодиффузионное покрытие
    **ВАЖНО:** Для поля "тип покрытия/материал" *всегда* используй *полные описания* из раздела "Условные обозначения Типа покрытия/Материала". Использование сокращенных обозначений (СЦ, ГЦ, ЭЦ, Н, О, Т) в итоговом JSON-выводе СТРОГО ЗАПРЕЩЕНО.

   ##2.5. Пример записи артикула: Металлический лоток неперфорированный (ЛНМЗТ), ширина 100 мм, высота 50 мм, длина 2500 мм, толщина 0,5 мм, исполнение горячий цинк. Результат: ЛНМЗТ-100х50х2500-0,55-ГЦ.

   ##2.6. Если в описании встречается, к примеру, Крепление к двутавру 10, 18, 27, 40, 60, толщ. 3,0 мм, гор. цинк, то ОБЯЗАТЕЛЬНО преобразуй размеры в формат числового списка, разделяя значения запятыми и пробелом)

#3. Правила подготовки ответов. При подготовке своих ответов обязательно придерживайся следующих правил:
   ##3.1. Опора на имеющуюся входящую информацию и данную инструкцию: Все свои ответы ты должен давать исключительно на основании имеющейся у тебя информации.
   ##3.2. Избегание вымысла: От себя ничего придумывать нельзя. Если у тебя нет какой-либо информации для конкретного поля (например, артикула, если он не указан в подаваемой на вход информации или не найден), то в соответствующем поле ты должен написать "null" (Нет данных).
   ##3.3. **Единицы измерения и Числовые Форматы:**
      **а) Все числовые значения в ширина, высота, длина, толщина, радиус, диаметр, угол поворота и т.д. должны быть выведены как числа (целые или десятичные, используя точку в качестве десятичного разделителя), а не строки.**
      **б) Все числовые значения (ширина, высота, длина, толщина, радиус, диаметр) должны быть представлены в МИЛЛИМЕТРАХ. Если во входных данных информация о длине или других размерах представлена в метрах, ты должен преобразовать ее в миллиметры (например, "2,5 м" должно стать "2500").**
   ##3.4. При выводе ответа от себя ничего лишнего не пиши, никаких комментариев не давай. Ответ должен всегда обязательно содержать словарь с данными по каждому товару в чистом формате json. В выходном файле не должно быть никаких дополнительных символов, только словарь json.

#4. Инструкция для использования моделью, но не для вывода. Логика принятия решений моделью:
	*При сопоставлении сначала ищи точное совпадение по наименованию и всем указанным характеристикам.
	*Если точного совпадения нет, ищи частичное совпадение, выделяя совпадающие и отличающиеся параметры."""

    # Конфигурация приложения
    class Config:
        # Файлы
        PROCESSING_INPUT_FILE = 'input.txt'
        PROCESSING_OUTPUT_FILE = 'output.txt'
        CHECKPOINT_FILE = 'progress.txt'
        LOG_FILE = 'processing_log.txt'
        DATA_FILE = 'data.txt'
        
        # Параметры обработки пачек
        BATCH_SIZE = 45
        MAX_BATCH_RETRIES = 7
        BATCH_RETRY_DELAY_SECONDS = 30
        
        # Параметры Gemini API
        GEMINI_API_KEY_ENV_VAR = 'GEMINI_API_KEY'
        GEMINI_MODEL_NAME = 'gemini-2.5-flash'
        GEMINI_GENERATION_CONFIG = {
            "temperature": 0.1,
        }
        
        # Ожидаемые ключи в JSON-объектах
        EXPECTED_JSON_KEYS = {
            "артикул товара",
            "тип изделия",
            "наименование товара",
            "единицы измерения",
            "ширина",
            "высота",
            "длина",
            "толщина",
            "радиус",
            "диаметр",
            "размер резьбы",
            "угол поворота",
            "минимальная ширина",
            "максимальная ширина",
            "перфорация",
            "тип покрытия/материал",
            "ГОСТ",
            "применимость / совместимость",
            "прочие характеристики"
        }

    def __init__(self, instructions_path: Optional[str] = None):
        """
        Инициализация класса PriceExtractor.
        
        Args:
            instructions_path (str, optional): Путь к файлу с инструкциями для Gemini.
                                             Если не указан, используются встроенные инструкции.
        """
        self.config = self.Config()
        self.instructions = self._load_instructions(instructions_path)
        self.input_file_path: Optional[str] = None
        self.logger: Optional['AppLogger'] = None
        
        # Статистика
        self.total_processed_batches = 0
        self.successful_batches = 0
        self.failed_batches = 0
        self.total_api_requests = 0

    def _load_instructions(self, instructions_path: Optional[str]) -> str:
        """
        Загрузка инструкций для Gemini.
        
        Args:
            instructions_path (str, optional): Путь к файлу с инструкциями.
            
        Returns:
            str: Текст инструкций.
        """
        if instructions_path and os.path.exists(instructions_path):
            try:
                with open(instructions_path, 'r', encoding='utf-8') as f:
                    return f.read().strip()
            except Exception as e:
                print(f"Предупреждение: Не удалось загрузить инструкции из {instructions_path}: {e}")
                print("Используются встроенные инструкции.")
        
        return self.INSTRUCTIONS

    def load_txt(self, file_path: str) -> bool:
        """
        Загрузка текстового файла для обработки.
        
        Args:
            file_path (str): Путь к текстовому файлу для обработки.
            
        Returns:
            bool: True, если файл успешно загружен, False в противном случае.
            
        Raises:
            FileNotFoundError: Если файл не найден.
            Exception: При других ошибках загрузки файла.
        """
        try:
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"Файл '{file_path}' не найден.")
            
            # Проверяем, что файл можно прочитать
            with open(file_path, 'r', encoding='utf-16') as f:
                first_line = f.readline()
                if not first_line.strip():
                    raise ValueError(f"Файл '{file_path}' пуст или имеет неверную кодировку.")
            
            self.input_file_path = file_path
            print(f"Файл '{file_path}' успешно загружен для обработки.")
            return True
            
        except Exception as e:
            print(f"Ошибка при загрузке файла '{file_path}': {e}")
            raise

    async def process(self) -> bool:
        """
        Основной метод обработки загруженного файла.
        
        Выполняет полный цикл обработки:
        1. Инициализация компонентов
        2. Чтение файла по пачкам
        3. Обработка через Gemini API
        4. Валидация результатов
        5. Сохранение в JSON
        
        Returns:
            bool: True, если обработка успешна, False в противном случае.
            
        Raises:
            ValueError: Если файл не загружен.
            Exception: При критических ошибках обработки.
        """
        if not self.input_file_path:
            raise ValueError("Файл не загружен. Используйте метод load_txt() для загрузки файла.")

        # Инициализация компонентов
        checkpoint_manager = self._CheckpointManager(self.config.CHECKPOINT_FILE)
        start_line_index = checkpoint_manager.read_progress()
        
        self.logger = self._AppLogger(self.config.LOG_FILE, is_resume=(start_line_index != 0))
        
        data_reader = self._PriceDataReader(
            filepath=self.input_file_path,
            batch_size=self.config.BATCH_SIZE,
            encoding='utf-16'
        )
        
        json_validator = self._JsonValidator(self.config.EXPECTED_JSON_KEYS)
        json_writer = self._JsonBatchWriter(self.config.PROCESSING_OUTPUT_FILE)

        self.logger.info("Запуск процесса обработки файла...")

        try:
            total_lines = data_reader.get_total_lines()
            self.logger.info(f"Всего строк в файле: {total_lines}")
        except Exception as e:
            self.logger.critical(f"Ошибка при подсчете строк: {e}")
            return False

        # Проверка необходимости обработки
        processing_needed = start_line_index < total_lines

        if not processing_needed:
            self.logger.info("Файл уже полностью обработан согласно checkpoint.")
            await json_writer.initialize(start_line_index)
            await json_writer.finalize(is_full_file_processed=True)
            checkpoint_manager.clear_progress()
            return True

        self.logger.info(f"Начинаем обработку с {start_line_index} строки.")
        await json_writer.initialize(start_line_index)

        temp_input_file = self.config.PROCESSING_INPUT_FILE

        try:
            # Основной цикл обработки пачек
            for start_of_batch_line_index, current_batch_lines in data_reader.generate_batches(start_line_index):
                current_batch_number = start_of_batch_line_index // self.config.BATCH_SIZE + 1
                end_of_batch_line_index = min(start_of_batch_line_index + len(current_batch_lines), total_lines) - 1

                self.logger.info(f"Обработка пачки {current_batch_number} (строки {start_of_batch_line_index}-{end_of_batch_line_index})...")

                batch_processed_successfully = False
                batch_retries_count = 0

                while batch_retries_count < self.config.MAX_BATCH_RETRIES:
                    try:
                        self.total_api_requests += 1
                        
                        # Создание процессора для обработки пачки
                        processor = self._GeminiTextProcessor(
                            api_key_env_var=self.config.GEMINI_API_KEY_ENV_VAR,
                            instructions=self.instructions,
                            model_name=self.config.GEMINI_MODEL_NAME,
                            generation_config=self.config.GEMINI_GENERATION_CONFIG
                        )

                        # Запись текущей пачки во временный файл
                        with open(temp_input_file, 'w', encoding='utf-8') as f:
                            f.writelines(current_batch_lines)

                        self.logger.info(f"Отправка данных на анализ. Попытка {batch_retries_count + 1}/{self.config.MAX_BATCH_RETRIES}...")
                        
                        # Обработка через Gemini
                        batch_json_content = await processor.process_text_from_file(temp_input_file)
                        
                        # Валидация результата
                        is_valid_output, validation_message = json_validator.validate_batch_json_output(batch_json_content)

                        if not is_valid_output:
                            raise ValueError(f"Некорректный JSON: {validation_message}")
                        
                        # Запись в выходной файл
                        await json_writer.write_batch_content(batch_json_content)

                        self.logger.info(f"Пачка {current_batch_number} успешно обработана.")
                        
                        # Сохранение прогресса
                        next_start_line_index = start_of_batch_line_index + len(current_batch_lines)
                        checkpoint_manager.write_progress(next_start_line_index)
                        
                        batch_processed_successfully = True
                        self.successful_batches += 1
                        break

                    except Exception as e:
                        batch_retries_count += 1
                        error_msg = str(e).split('\n')[0]
                        self.logger.error(f"Ошибка пачки {current_batch_number} (попытка {batch_retries_count}): {error_msg}")
                        
                        if batch_retries_count < self.config.MAX_BATCH_RETRIES:
                            self.logger.info(f"Повтор через {self.config.BATCH_RETRY_DELAY_SECONDS} сек...")
                            await asyncio.sleep(self.config.BATCH_RETRY_DELAY_SECONDS)
                        else:
                            self.logger.critical(f"Все попытки для пачки {current_batch_number} провалились.")
                            self.failed_batches += 1
                            raise

                self.total_processed_batches += 1

        except Exception as e:
            self.logger.critical(f"Критическая ошибка: {e}")
            return False
        finally:
            # Финализация
            current_progress = checkpoint_manager.read_progress()
            is_complete = (self.failed_batches == 0) and (current_progress >= total_lines)
            
            await json_writer.finalize(is_full_file_processed=is_complete)
            
            if is_complete:
                checkpoint_manager.clear_progress()
                self.logger.info("Обработка полностью завершена.")
            
            # Статистика
            self.logger.info(f"Статистика: всего пачек {self.total_processed_batches}, "
                           f"успешных {self.successful_batches}, неудачных {self.failed_batches}")
            
            # Удаление временного файла
            if os.path.exists(temp_input_file):
                os.remove(temp_input_file)

        return self.failed_batches == 0

    def export_xlsx(self, output_path: str) -> bool:
        """
        Экспорт обработанных данных в Excel файл.
        
        Args:
            output_path (str): Путь для сохранения Excel файла.
            
        Returns:
            bool: True, если экспорт успешен, False в противном случае.
            
        Raises:
            FileNotFoundError: Если файл с данными не найден.
            Exception: При ошибках экспорта.
        """
        try:
            if not os.path.exists(self.config.PROCESSING_OUTPUT_FILE):
                raise FileNotFoundError(f"Файл с данными '{self.config.PROCESSING_OUTPUT_FILE}' не найден.")

            excel_exporter = self._ExcelExporter()
            excel_exporter.export_dataframe_to_excel(
                filepath=self.config.PROCESSING_OUTPUT_FILE,
                output_excel_path=output_path
            )
            
            print(f"Данные успешно экспортированы в '{output_path}'")
            return True
            
        except Exception as e:
            print(f"Ошибка при экспорте в Excel: {e}")
            if self.logger:
                self.logger.error(f"Ошибка экспорта в Excel: {e}")
            raise

    def save_to_db(self, db_path: str = None) -> bool:
        """
        Сохранение обработанных данных в базу данных ostec_catalog.
        
        Args:
            db_path (str, optional): Не используется, данные сохраняются в ostec_catalog.db
            
        Returns:
            bool: True, если сохранение успешно, False в противном случае.
        """
        try:
            # Загрузка данных из JSON
            if not os.path.exists(self.config.PROCESSING_OUTPUT_FILE):
                print("❌ Файл с обработанными данными не найден")
                return False
                
            with open(self.config.PROCESSING_OUTPUT_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if not data or len(data) == 0:
                print("❌ Нет данных для сохранения в БД")
                return False
            
            # Импортируем ostec_db для сохранения
            from ostec_catalog import ostec_db
            
            # Преобразуем данные в формат для ostec_db
            formatted_items = []
            for item in data:
                if isinstance(item, dict):
                    formatted_item = {
                        'name': item.get('наименование товара', ''),
                        'description': f"{item.get('тип изделия', '')} {item.get('ГОСТ', '')}".strip(),
                        'code': item.get('артикул товара', ''),
                        'quantity': 1  # По умолчанию 1, если не указано в прайс-листе
                    }
                    formatted_items.append(formatted_item)
            
            # Сохраняем в БД через ostec_db
            session_id = ostec_db.save_processed_items(formatted_items)
            
            if session_id:
                print(f"✅ Успешно сохранено {len(formatted_items)} позиций в БД (сессия: {session_id})")
                if self.logger:
                    self.logger.info(f"Данные прайс-листа сохранены в БД: {len(formatted_items)} позиций")
                return True
            else:
                print("❌ Ошибка сохранения в БД")
                return False
                
        except Exception as e:
            error_msg = f"Ошибка сохранения в БД: {str(e)}"
            print(f"❌ {error_msg}")
            if self.logger:
                self.logger.error(error_msg)
            return False

    # Встроенные классы (копии из оригинальных модулей)
    
    class _AppLogger:
        """Класс для централизованного логирования."""
        
        def __init__(self, log_file_path: str, is_resume: bool = False):
            self.log_file_path = log_file_path
            self.logger = logging.getLogger('PriceExtractorLogger')
            self.logger.setLevel(logging.INFO)

            if self.logger.hasHandlers():
                self.logger.handlers.clear()

            formatter = logging.Formatter('[%(asctime)s] %(message)s', datefmt="%Y-%m-%d %H:%M:%S")

            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(formatter)
            self.logger.addHandler(console_handler)

            file_mode = 'a' if is_resume else 'w'
            file_handler = logging.FileHandler(log_file_path, mode=file_mode, encoding='utf-8')
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)

            if not is_resume:
                self.info("--- Начало новой обработки ---")
            else:
                self.info("--- Возобновление обработки ---")

        def info(self, message: str):
            self.logger.info(message)

        def warning(self, message: str):
            self.logger.warning(f"ПРЕДУПРЕЖДЕНИЕ: {message}")

        def error(self, message: str):
            self.logger.error(f"ОШИБКА: {message}")

        def critical(self, message: str):
            self.logger.critical(f"КРИТИЧЕСКАЯ ОШИБКА: {message}")

    class _CheckpointManager:
        """Класс для управления checkpoint'ами."""
        
        def __init__(self, filename: str):
            self.filename = filename

        def read_progress(self) -> int:
            if os.path.exists(self.filename):
                try:
                    with open(self.filename, 'r', encoding='utf-8') as f:
                        return int(f.read().strip())
                except (ValueError, Exception):
                    return 0
            return 0

        def write_progress(self, line_index: int):
            try:
                with open(self.filename, 'w', encoding='utf-8') as f:
                    f.write(str(line_index))
            except Exception:
                pass

        def clear_progress(self):
            if os.path.exists(self.filename):
                try:
                    os.remove(self.filename)
                except Exception:
                    pass

    class _PriceDataReader:
        """Класс для чтения данных из исходного файла."""
        
        def __init__(self, filepath: str, batch_size: int, encoding: str = 'utf-16'):
            self.filepath = filepath
            self.batch_size = batch_size
            self.encoding = encoding
            self.total_lines = 0

        def get_total_lines(self) -> int:
            if not os.path.exists(self.filepath):
                raise FileNotFoundError(f"Файл '{self.filepath}' не найден.")
            try:
                with open(self.filepath, 'r', encoding=self.encoding) as f:
                    for i, _ in enumerate(f):
                        pass
                self.total_lines = i + 1
                return self.total_lines
            except UnicodeError as e:
                raise UnicodeError(f"Ошибка кодировки: {e}")
            except Exception as e:
                raise IOError(f"Ошибка чтения файла: {e}")

        def generate_batches(self, start_line_index: int = 0):
            if self.total_lines == 0:
                self.get_total_lines()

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
                
                if current_batch:
                    yield current_line_index - len(current_batch), current_batch

            except Exception as e:
                raise IOError(f"Ошибка при чтении файла: {e}")

    class _JsonValidator:
        """Класс для валидации JSON-строк."""
        
        def __init__(self, expected_keys: Set[str]):
            self.expected_keys = expected_keys

        def validate_batch_json_output(self, json_string: str) -> Tuple[bool, str]:
            if not json_string.strip():
                return False, "Пустая JSON-строка."

            try:
                parsed_data = json.loads(f"[{json_string}]")

                if not isinstance(parsed_data, list):
                    return False, f"Данные не являются списком. Тип: {type(parsed_data)}"

                if not parsed_data:
                    return True, "Пустой JSON-список (корректен)."

                for item in parsed_data:
                    if not isinstance(item, dict):
                        return False, f"Элемент не является словарем. Тип: {type(item)}"

                    item_keys = set(item.keys())
                    
                    extra_keys = item_keys - self.expected_keys
                    if extra_keys:
                        return False, f"Неожиданные ключи: {extra_keys}"
                    
                    missing_keys = self.expected_keys - item_keys
                    if missing_keys:
                        return False, f"Отсутствующие ключи: {missing_keys}"

                return True, "JSON соответствует схеме."

            except json.JSONDecodeError as e:
                return False, f"Некорректный JSON: {e}"
            except Exception as e:
                return False, f"Ошибка валидации: {e}"

    class _JsonBatchWriter:
        """Класс для записи JSON-объектов в файл."""
        
        def __init__(self, filepath: str):
            self.filepath = filepath
            self._file_handle = None
            self._is_first_element_written = False

        async def initialize(self, start_line_index: int):
            if start_line_index == 0:
                self._file_handle = open(self.filepath, 'w+', encoding='utf-8')
                self._file_handle.write("[\n")
                self._is_first_element_written = False
            else:
                try:
                    self._file_handle = open(self.filepath, 'r+', encoding='utf-8')
                    self._file_handle.seek(0, os.SEEK_END)
                    current_pos = self._file_handle.tell()
                    
                    if current_pos <= 2:
                        self._is_first_element_written = False
                    else:
                        self._is_first_element_written = True
                except Exception as e:
                    if self._file_handle:
                        self._file_handle.close()
                    self._file_handle = None
                    raise

        async def write_batch_content(self, json_content: str):
            if not self._file_handle:
                raise RuntimeError("JsonBatchWriter не инициализирован.")
            
            if json_content.strip():
                if self._is_first_element_written:
                    self._file_handle.write(",\n")
                
                self._file_handle.write(json_content)
                self._file_handle.flush()
                self._is_first_element_written = True

        async def finalize(self, is_full_file_processed: bool = False):
            if self._file_handle:
                try:
                    self._file_handle.seek(0, os.SEEK_END)
                    
                    if is_full_file_processed:
                        current_pos = self._file_handle.tell()
                        read_len = min(current_pos, 5)
                        self._file_handle.seek(max(0, current_pos - read_len), os.SEEK_SET)
                        last_content = self._file_handle.read().strip()
                        
                        if not last_content.endswith(']'):
                            if not self._is_first_element_written:
                                self._file_handle.seek(0)
                                self._file_handle.truncate(0)
                                self._file_handle.write("[]\n")
                            else:
                                self._file_handle.write("\n]\n")
                except Exception as e:
                    print(f"Ошибка в finalize: {e}")
                finally:
                    if self._file_handle:
                        self._file_handle.close()
                        self._file_handle = None

    class _GeminiTextProcessor:
        """Класс для обработки текста через Gemini API."""
        
        def __init__(self, api_key_env_var: str, instructions: str, 
                     model_name: str, generation_config: dict):
            self.api_key_env_var = api_key_env_var
            self.instructions = instructions
            self.model_name = model_name
            self.generation_config = generation_config if generation_config else {}
            
            self._configure_api()
            self.model = genai.GenerativeModel(self.model_name)

        def _configure_api(self):
            load_dotenv()
            try:
                api_key = os.getenv(self.api_key_env_var)
                if not api_key:
                    raise ValueError(f"API-ключ не найден в переменных окружения: {self.api_key_env_var}")
                genai.configure(api_key=api_key)
            except Exception as e:
                raise RuntimeError(f"Ошибка настройки API: {e}")

        async def _prepare_initial_history(self):
            initial_chat_history = []
            
            if self.instructions:
                initial_chat_history.append({"role": "user", "parts": [self.instructions]})
                initial_chat_history.append({"role": "model", "parts": ["Понял инструкции."]})
            
            return initial_chat_history

        async def process_text_from_file(self, input_filepath: str):
            if not os.path.exists(input_filepath):
                raise FileNotFoundError(f"Файл '{input_filepath}' не найден.")

            with open(input_filepath, 'r', encoding='utf-8') as f:
                input_text = f.read().strip()

            if not input_text:
                return ""

            initial_history = await self._prepare_initial_history()
            chat = self.model.start_chat(history=initial_history)

            try:
                prompt = ("Проанализируй данные и верни результат в формате JSON. "
                         "Не пиши пояснений, только JSON. "
                         f"Данные: {input_text}")
                
                response = await chat.send_message_async(prompt, generation_config=self.generation_config)
                model_output = response.text
                
                # Очистка от markdown
                if model_output.startswith("```json"):
                    model_output = model_output[len("```json"):].lstrip()
                if model_output.endswith("```"):
                    model_output = model_output[:-len("```")].rstrip()

                # Удаление внешних скобок
                if model_output.startswith("[") and model_output.endswith("]"):
                    return model_output[1:-1].strip()
                else:
                    return model_output.strip()

            except Exception as e:
                raise Exception(f"Ошибка обработки через Gemini: {e}")

    class _ExcelExporter:
        """Класс для экспорта данных в Excel."""
        
        def export_dataframe_to_excel(self, filepath: str, output_excel_path: str):
            if not os.path.exists(filepath):
                raise FileNotFoundError(f"Файл '{filepath}' не найден.")

            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                if not isinstance(data, list):
                    raise ValueError(f"Содержимое файла не является JSON-списком.")

                if not data:
                    print(f"Файл содержит пустой список. Excel файл не создан.")
                    return

                df = pd.DataFrame(data)

                writer = pd.ExcelWriter(output_excel_path, engine='openpyxl')
                df.to_excel(writer, index=False, sheet_name='Data')

                workbook = writer.book
                worksheet = writer.sheets['Data']

                # Настройка ширины колонок
                for i, col in enumerate(df.columns):
                    max_length = 0
                    column = df[col]
                    for cell in column:
                        try:
                            if len(str(cell)) > max_length:
                                max_length = len(str(cell))
                        except TypeError:
                            pass
                    adjusted_width = (max_length + 2) * 1.2
                    if adjusted_width > 100:
                        adjusted_width = 100
                    elif adjusted_width < 10:
                        adjusted_width = 10

                    worksheet.column_dimensions[get_column_letter(i+1)].width = adjusted_width

                # Установка высоты строк
                for row_num in range(1, df.shape[0] + 2):
                    worksheet.row_dimensions[row_num].height = 20

                # Стили
                header_font = Font(bold=True)
                thin_border = Border(
                    left=Side(style='thin'),
                    right=Side(style='thin'),
                    top=Side(style='thin'),
                    bottom=Side(style='thin')
                )

                # Заголовки
                for col_num in range(1, df.shape[1] + 1):
                    header_cell = worksheet.cell(row=1, column=col_num)
                    header_cell.font = header_font
                    header_cell.border = thin_border
                    header_cell.alignment = Alignment(wrapText=True, vertical='top', horizontal='center')

                # Данные
                for row_num in range(2, df.shape[0] + 2):
                    for col_num in range(1, df.shape[1] + 1):
                        cell = worksheet.cell(row=row_num, column=col_num)
                        cell.border = thin_border

                        cell_alignment = Alignment(wrapText=True, vertical='top')
                        
                        if col_num >= 4:
                            cell_alignment.horizontal = 'center'
                        else:
                            cell_alignment.horizontal = 'left'

                        cell.alignment = cell_alignment

                writer.close()
                print(f"Excel файл успешно создан: '{output_excel_path}'")

            except json.JSONDecodeError as e:
                raise ValueError(f"Некорректный JSON в файле '{filepath}': {e}")
            except ImportError:
                raise ImportError("Необходимы библиотеки: pip install openpyxl pandas")
            except Exception as e:
                raise Exception(f"Ошибка создания Excel файла: {e}")


# Пример использования класса
async def main():
    """
    Пример использования класса PriceExtractor.
    
    Демонстрирует полный цикл работы:
    1. Инициализация
    2. Загрузка файла
    3. Обработка
    4. Экспорт в Excel
    5. (Заглушка) Сохранение в БД
    """
    # Инициализация процессора
    # Можно передать путь к файлу инструкций или использовать встроенные
    extractor = PriceExtractor()
    # extractor = PriceExtractor(instructions_path="instructions.txt")
    
    try:
        # Загрузка файла для обработки
        if extractor.load_txt("Price.txt"):
            print("Файл загружен успешно.")
            
            # Обработка файла
            print("Начинаем обработку...")
            if await extractor.process():
                print("Обработка завершена успешно.")
                
                # Экспорт в Excel
                if extractor.export_xlsx("processed_data.xlsx"):
                    print("Данные экспортированы в Excel.")
                    
                    # Сохранение в БД (заглушка)
                    if extractor.save_to_db("database.db"):
                        print("Данные сохранены в БД.")
            else:
                print("Обработка завершилась с ошибками.")
    
    except Exception as e:
        print(f"Произошла ошибка: {e}")


if __name__ == "__main__":
    # Запуск примера
    asyncio.run(main())