# app_metizy_complects_colab

import os
import pandas as pd
import matplotlib
from google.colab import files

uploaded = files.upload()

# функция обработки файла Metizy_complects_sourse.xlsx
def get_comlects(path):
  # Возвращает датафрейм со столбцами:
  # Код, Артикул, Наименование, Комплекты
  # В поле Комплекты находятся кортежи с комплектующими в формате:
  # (Артикул, Количество), где Количество указано на 1 ед. изделия

  # ---- 1. Читаем файл «как есть», без заголовков
  raw = pd.read_excel(path, header=None)

  # ---- 2. Ищем индекс строки, где в первом столбце 'Код', а во втором 'Артикул'
  mask = (raw[0] == 'Код') & (raw[1] == 'Артикул')
  header_idx = raw.index[mask][0]           # номер нужной строки

  # ---- 3. Перечитываем файл, указав header=header_idx
  df = pd.read_excel(path, header=header_idx)     # готовый DataFrame

  # ---- 4. Базовые параметры ------------------------------------
  base_cols = ['Код', 'Артикул', 'Наименование']
  pair_start_col = 4        # 5-й столбец по счёту → индекс 4

  # ---- 5. Функция извлечения пар -------------------------------
  def extract_pairs(row) -> tuple:
      pairs = []
      for i in range(pair_start_col, len(row), 2):
          art = row.iat[i]
          qty = row.iat[i + 1] if i + 1 < len(row) else None
          if pd.notna(art) and pd.notna(qty):
              pairs.append((art, qty))          # сразу кортеж
      return tuple(pairs)                       # ← кортеж-из-кортежей

  # ---- 6. Формируем итоговый DataFrame -------------------------
  new_df = df[base_cols].copy()
  new_df['Комплектация'] = df.apply(extract_pairs, axis=1)

  # ---- 7. Оставляем строки с непустой комплектацией ------------
  new_df = new_df[new_df['Комплектация'].astype(bool)].copy()

  # ---- 8. Удаляем дубликаты ------------------------------------
  new_df = new_df.drop_duplicates().reset_index(drop=True)
  return new_df

# Читаем и обрабатываем файл
path = 'Metizy_complects_sourse.xlsx'
new_df = get_comlects(path)

# выводим первые и последние 5 строк
pd.concat([new_df.head(), new_df.tail()])

# 9. строим словарь «артикул → комплектующие» ----------------------------
comp_map = dict(zip(new_df['Артикул'], new_df['Комплектация']))

# 10. рекурсивный сбор всех вложений --------------------------------------
#     кортеж → (child_art, qty, parent_art, eff_qty)
# -----------------------------------------------
def all_components(parent_art: str,
                   mult: int = 1,
                   seen: set[str] | None = None) -> list[tuple]:
    """
    Возвращает список кортежей (child_art, qty, parent_art, eff_qty)
    для всех уровней вложенности одного корневого артикула.
    eff_qty — количество детали на ОДНУ единицу корня.
    """
    if seen is None:
        seen = set()
    if parent_art in seen:                      # защита от циклов
        return []
    seen.add(parent_art)

    out = []
    for child_art, qty in comp_map.get(parent_art, ()):
        eff_qty = qty * mult                   # ← учитываем родителей
        out.append((child_art, qty, parent_art, eff_qty))
        # рекурсивно уходим глубже, передавая новый множитель eff_qty
        out.extend(all_components(child_art, eff_qty, seen.copy()))
    return out

# 11. формируем столбец «Комплектация_все» -------------------------------
new_df['Комплектация_все'] = new_df['Артикул'].apply(
    lambda art: tuple(all_components(art))
)

# выводим первые и последние 5 строк
pd.concat([new_df.head(), new_df.tail()])

# ---12. Переименовываем исходный столбец -----------------------
new_df = new_df.rename(columns={'Комплектация': 'Комплектация_исходная'})

# ---13. Функция агрегации комплектующих,  ------------------------
# оставляем только уникальные вложенные артикулы, количество суммируем
def aggregate_components(all_links: tuple) -> tuple:
    """
    Принимает кортеж связей (child_art, qty, parent_art)
    возвращает кортеж уникальных (child_art, Σqty).
    """
    totals = {}
    for child, _, _, eff_qty in all_links:          # parent_art не нужен
        totals[child] = totals.get(child, 0) + eff_qty
    # итог: кортеж, чтобы столбец оставался хэшируемым
    return tuple((child, qty) for child, qty in totals.items())

# ---14. Строим новый столбец 'Комплектация' --------------------
new_df['Комплектация'] = new_df['Комплектация_все'].apply(aggregate_components)

# выводим первые и последние 5 строк
pd.concat([new_df.head(), new_df.tail()])

# сохраняем в Excel
new_df.to_excel('Metizy_complects.xlsx', index=False)

# сохраняем в JSON
# new_df.to_json('metizy.json', orient='records', force_ascii=False, indent=2)