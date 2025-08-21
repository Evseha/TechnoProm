# train_article_ner_final.py
import spacy
from spacy.training import Example
import json
from pathlib import Path
import logging
from spacy.scorer import Scorer
import random

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("training_log_final_A.txt", encoding="utf-8"),
        logging.StreamHandler()
    ]
)


def load_data(jsonl_file):
    """Загружает данные из JSONL и конвертирует в формат spaCy"""
    TRAIN_DATA = []
    with open(jsonl_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, start=1):
            try:
                item = json.loads(line.strip())
                text = item['text']
                entities = [(ent['start'], ent['end'], ent['label']) for ent in item['entities']]
                TRAIN_DATA.append((text, {"entities": entities}))
            except Exception as e:
                logging.warning(f"Пропущена строка {line_num}: {e}")
    logging.info(f"✅ Загружено {len(TRAIN_DATA)} примеров из {jsonl_file}")
    return TRAIN_DATA


def create_examples(nlp, data):
    """Создает список Example объектов для инициализации"""
    examples = []
    for text, annotations in data:
        doc = nlp.make_doc(text)
        example = Example.from_dict(doc, annotations)
        examples.append(example)
    return examples


def evaluate_model_custom(nlp, eval_data):
    """Кастомная функция оценки, которая сравнивает текстовые сущности"""
    if not eval_data:
        return None

    total_true = 0
    total_pred = 0
    total_correct = 0

    for text, annotations in eval_data:
        # Истинные сущности
        true_entities = set()
        for start, end, label in annotations["entities"]:
            true_entities.add(text[start:end])
            total_true += 1

        # Предсказанные сущности
        doc = nlp(text)
        pred_entities = set([ent.text for ent in doc.ents])
        total_pred += len(pred_entities)

        # Совпадения
        correct = len(true_entities & pred_entities)
        total_correct += correct

    # Вычисляем метрики
    precision = total_correct / total_pred if total_pred > 0 else 0.0
    recall = total_correct / total_true if total_true > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    return {
        "ents_p": precision,
        "ents_r": recall,
        "ents_f": f1
    }


def debug_predictions(nlp, valid_data, iteration):
    """Отладочная функция для анализа предсказаний"""
    logging.info(f"\n=== Отладка предсказаний (итерация {iteration}) ===")
    
    # Выбираем 3 случайных примера
    sample_size = min(3, len(valid_data))
    random_indices = random.sample(range(len(valid_data)), sample_size)
    
    for i, idx in enumerate(random_indices):
        text, annotations = valid_data[idx]
        doc = nlp(text)
        true_entities = [text[s:e] for s, e, l in annotations["entities"]]
        pred_entities = [ent.text for ent in doc.ents]
        
        logging.info(f"Случайный пример {i+1} (индекс {idx}):")
        logging.info(f"  Текст: {text[:80]}...")
        logging.info(f"  Истинные сущности: {true_entities}")
        logging.info(f"  Предсказанные сущности: {pred_entities}")
        logging.info(f"  Количество предсказанных: {len(doc.ents)}")
        
        # Проверяем совпадения
        matches = set(true_entities) & set(pred_entities)
        logging.info(f"  Совпадения: {matches}")
        
        if not pred_entities:
            logging.info("  ❌ Модель не предсказала ни одной сущности!")
        elif not matches:
            logging.info("  ❌ Модель предсказала, но не совпало с истинными!")
        else:
            logging.info("  ✅ Есть совпадения!")
        
        logging.info("")


def train_ner_model(
        train_file,
        valid_file=None,
        output_dir="article_ner_model_A",
        n_iter=15,
        dropout=0.25
):
    """Обучает модель NER на артикулах с кастомной оценкой"""
    # Создаем пустую модель для русского языка
    nlp = spacy.load("A_data/tokenizer")

    # Добавляем компонент NER
    if "ner" not in nlp.pipe_names:
        ner = nlp.add_pipe("ner")
    else:
        ner = nlp.get_pipe("ner")

    # Загружаем данные
    logging.info("Загрузка обучающих данных...")
    train_data = load_data(train_file)

    valid_data = []
    if valid_file:
        logging.info("Загрузка валидационных данных...")
        valid_data = load_data(valid_file)

    # Извлекаем все метки
    labels = set()
    for _, annotations in train_data:
        for start, end, label in annotations["entities"]:
            labels.add(label)
    for label in labels:
        ner.add_label(label)
    logging.info(f"Метки: {labels}")

    # ВАЖНО: Инициализируем модель с Example объектами
    logging.info("Инициализация модели...")
    examples = create_examples(nlp, train_data)
    nlp.initialize(lambda: examples)
    logging.info("✅ Модель инициализирована!")

    # Обучение
    other_pipes = [pipe for pipe in nlp.pipe_names if pipe != "ner"]
    with nlp.disable_pipes(*other_pipes):
        optimizer = nlp.begin_training()

        logging.info("🚀 Начало обучения...")
        for itn in range(n_iter):
            random.shuffle(train_data)
            losses = {}
            for text, annotations in train_data:
                doc = nlp.make_doc(text)
                example = Example.from_dict(doc, annotations)
                nlp.update([example], drop=dropout, sgd=optimizer, losses=losses)

            # Оценка на валидации с кастомной функцией
            if valid_data:
                val_metrics = evaluate_model_custom(nlp, valid_data)
                logging.info(
                    f"Iteration {itn + 1}/{n_iter} | "
                    f"Loss: {losses.get('ner', 0):.4f} | "
                    f"Val F1: {val_metrics['ents_f']:.4f} | "
                    f"P: {val_metrics['ents_p']:.4f} | "
                    f"R: {val_metrics['ents_r']:.4f}"
                )
                
                # Отладка предсказаний каждые 10 итераций
                if (itn + 1) % 10 == 0:
                    debug_predictions(nlp, valid_data, itn + 1)
            else:
                logging.info(
                    f"Iteration {itn + 1}/{n_iter} | "
                    f"Loss: {losses.get('ner', 0):.4f}"
                )

    # Сохраняем модель
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)
    nlp.to_disk(output_path)
    logging.info(f"✅ Модель сохранена в {output_path}")

    # Финальная оценка и отладка
    if valid_data:
        final_metrics = evaluate_model_custom(nlp, valid_data)
        logging.info("📊 Финальные метрики на валидации:")
        logging.info(f"  F1-score:  {final_metrics['ents_f']:.4f}")
        logging.info(f"  Precision: {final_metrics['ents_p']:.4f}")
        logging.info(f"  Recall:    {final_metrics['ents_r']:.4f}")
        
        # Финальная отладка
        debug_predictions(nlp, valid_data, "FINAL")


if __name__ == "__main__":
    train_ner_model(
        train_file="A_data/train.jsonl",
        valid_file="A_data/valid.jsonl",
        output_dir="article_ner_model_A",
        n_iter=15,
        dropout=0.25
    ) 