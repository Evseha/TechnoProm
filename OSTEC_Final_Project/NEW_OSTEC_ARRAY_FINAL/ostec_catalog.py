

import sqlite3
import json
import os
from datetime import datetime
from typing import List, Dict, Optional


class OstecCatalogDB:
    """Класс для работы с базой данных ostec_catalog.db (ТОЛЬКО продукция OSTEC)"""
    
    def __init__(self, db_path: str = "ostec_catalog.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных при первом запуске"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Создаем таблицу для сохранения обработанных данных OSTEC
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS ostec_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    item_name TEXT NOT NULL,
                    item_description TEXT,
                    item_code TEXT,
                    quantity INTEGER DEFAULT 1,
                    price REAL DEFAULT 0.0,
                    category TEXT,
                    gost TEXT,
                    coating TEXT,
                    raw_data TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Создаем таблицу для результатов маппинга OSTEC
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS ostec_mapping_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    original_item TEXT NOT NULL,
                    mapped_item TEXT,
                    confidence REAL DEFAULT 0.0,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Создаем таблицу для сессий OSTEC
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS ostec_sessions (
                    session_id TEXT PRIMARY KEY,
                    source_type TEXT DEFAULT 'price_list',  -- 'price_list', 'excel_import'
                    file_name TEXT,
                    total_items INTEGER DEFAULT 0,
                    processed_items INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.commit()
            conn.close()
            print(f"✅ База данных OSTEC {self.db_path} инициализирована успешно")
            
        except Exception as e:
            print(f"❌ Ошибка инициализации БД OSTEC: {e}")
    
    def save_processed_items(self, items: List[Dict], session_id: str = None, source_type: str = "price_list") -> str:
        """Сохранение обработанных данных OSTEC (из прайс-листов или Excel)"""
        if not session_id:
            session_id = f"ostec_session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Сохраняем сессию OSTEC
            cursor.execute('''
                INSERT OR REPLACE INTO ostec_sessions 
                (session_id, source_type, total_items, status, updated_at)
                VALUES (?, ?, ?, 'active', CURRENT_TIMESTAMP)
            ''', (session_id, source_type, len(items)))
            
            # Очищаем старые данные этой сессии
            cursor.execute('DELETE FROM ostec_items WHERE session_id = ?', (session_id,))
            
            # Сохраняем новые данные OSTEC
            saved_count = 0
            for item in items:
                if isinstance(item, dict):
                    # Обработка данных из прайс-листа (price_extractor)
                    if 'наименование товара' in item:
                        name = item.get('наименование товара', 'Неизвестно')
                        description = item.get('тип изделия', '')
                        code = item.get('артикул товара', '')
                        quantity = item.get('количество', 1)
                        price = item.get('цена', 0.0)
                        category = item.get('категория', '')
                        gost = item.get('ГОСТ', '')
                        coating = item.get('тип покрытия/материал', '')
                    # Обработка данных из Excel или других источников
                    else:
                        name = item.get('name', item.get('наименование товара', 'Неизвестно'))
                        description = item.get('description', item.get('тип изделия', ''))
                        code = item.get('code', item.get('артикул товара', ''))
                        quantity = item.get('quantity', item.get('количество', 1))
                        price = item.get('price', item.get('цена', 0.0))
                        category = item.get('category', item.get('категория', ''))
                        gost = item.get('gost', item.get('ГОСТ', ''))
                        coating = item.get('coating', item.get('тип покрытия/материал', ''))
                    
                    raw_data = json.dumps(item, ensure_ascii=False)
                    
                    cursor.execute('''
                        INSERT INTO ostec_items 
                        (session_id, item_name, item_description, item_code, quantity, price, category, gost, coating, raw_data)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (session_id, name, description, code, quantity, price, category, gost, coating, raw_data))
                    saved_count += 1
            
            conn.commit()
            conn.close()
            
            print(f"💾 Сохранено {saved_count} позиций OSTEC в БД с session_id: {session_id}")
            return session_id
            
        except Exception as e:
            print(f"❌ Ошибка сохранения OSTEC в БД: {e}")
            return None
    
    def get_latest_processed_items(self) -> tuple[List[Dict], str]:
        """Получение последних обработанных данных OSTEC"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Находим последнюю активную сессию OSTEC
            cursor.execute('''
                SELECT session_id, source_type, total_items, created_at 
                FROM ostec_sessions 
                WHERE status = 'active' 
                ORDER BY updated_at DESC 
                LIMIT 1
            ''')
            
            session_info = cursor.fetchone()
            if not session_info:
                conn.close()
                return [], "Нет данных OSTEC"
            
            session_id, source_type, total_items, created_at = session_info
            
            # Получаем все элементы этой сессии
            cursor.execute('''
                SELECT item_name, item_description, item_code, quantity, price, category, gost, coating, raw_data
                FROM ostec_items 
                WHERE session_id = ?
                ORDER BY id
            ''', (session_id,))
            
            items = []
            for row in cursor.fetchall():
                name, description, code, quantity, price, category, gost, coating, raw_data = row
                
                # Восстанавливаем объект из JSON
                try:
                    item = json.loads(raw_data)
                except:
                    item = {
                        'name': name,
                        'description': description,
                        'code': code,
                        'quantity': quantity,
                        'price': price,
                        'category': category,
                        'gost': gost,
                        'coating': coating
                    }
                
                items.append(item)
            
            conn.close()
            
            print(f"📖 Загружено {len(items)} позиций OSTEC из БД (сессия: {session_id})")
            return items, session_id
            
        except Exception as e:
            print(f"❌ Ошибка загрузки OSTEC из БД: {e}")
            return [], "Ошибка"
    
    def get_all_ostec_data(self) -> List[Dict]:
        """Получение всех данных OSTEC для сравнения"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT item_name, item_description, item_code, quantity, price, category, gost, coating, session_id
                FROM ostec_items 
                ORDER BY created_at DESC
            ''')
            
            items = []
            for row in cursor.fetchall():
                name, description, code, quantity, price, category, gost, coating, session_id = row
                items.append({
                    'name': name,
                    'description': description,
                    'code': code,
                    'quantity': quantity,
                    'price': price,
                    'category': category,
                    'gost': gost,
                    'coating': coating,
                    'session_id': session_id
                })
            
            conn.close()
            return items
            
        except Exception as e:
            print(f"❌ Ошибка получения всех данных OSTEC: {e}")
            return []
    
    def save_mapping_results(self, results: List[Dict], session_id: str):
        """Сохранение результатов маппинга OSTEC"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Очищаем старые результаты
            cursor.execute('DELETE FROM ostec_mapping_results WHERE session_id = ?', (session_id,))
            
            # Сохраняем новые результаты
            for result in results:
                cursor.execute('''
                    INSERT INTO ostec_mapping_results 
                    (session_id, original_item, mapped_item, confidence, status)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    session_id,
                    str(result.get('original', '')),
                    str(result.get('mapped', '')),
                    float(result.get('confidence', 0.0)),
                    result.get('status', 'completed')
                ))
            
            conn.commit()
            conn.close()
            
            print(f"💾 Сохранено {len(results)} результатов маппинга OSTEC")
            
        except Exception as e:
            print(f"❌ Ошибка сохранения результатов маппинга OSTEC: {e}")
    
    def compare_with_competitors(self, competitor_items: List[Dict]) -> List[Dict]:
        """Сравнение продукции OSTEC с конкурентами"""
        ostec_items, _ = self.get_latest_processed_items()
        
        comparison_results = []
        for ostec_item in ostec_items:
            for comp_item in competitor_items:
                similarity = self._calculate_similarity(ostec_item, comp_item)
                if similarity > 0.6:  # Порог схожести
                    comparison_results.append({
                        'ostec_item': ostec_item.get('name', ''),
                        'competitor_item': comp_item.get('name', ''),
                        'similarity_score': similarity,
                        'notes': f"Схожесть: {similarity:.1%}",
                        'ostec_code': ostec_item.get('code', ''),
                        'competitor_code': comp_item.get('code', ''),
                        'competitor_company': comp_item.get('company_name', 'Неизвестно')
                    })
        
        return comparison_results
    
    def _calculate_similarity(self, ostec_item: Dict, competitor_item: Dict) -> float:
        """Расчет схожести товаров OSTEC и конкурентов"""
        # Простой алгоритм сравнения названий
        ostec_name = ostec_item.get('name', '').lower()
        comp_name = competitor_item.get('name', '').lower()
        
        # Извлекаем ключевые слова
        ostec_words = set(word for word in ostec_name.split() if len(word) > 2)
        comp_words = set(word for word in comp_name.split() if len(word) > 2)
        
        if not ostec_words or not comp_words:
            return 0.0
        
        # Считаем пересечение слов
        common_words = ostec_words & comp_words
        total_words = ostec_words | comp_words
        
        similarity = len(common_words) / len(total_words) if total_words else 0.0
        
        # Дополнительные бонусы за схожесть кодов или описаний
        ostec_code = ostec_item.get('code', '').lower()
        comp_code = competitor_item.get('code', '').lower()
        
        if ostec_code and comp_code and ostec_code in comp_code or comp_code in ostec_code:
            similarity += 0.2
        
        return min(similarity, 1.0)
    
    def clear_all_data(self):
        """Очистка всех данных OSTEC"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("DELETE FROM ostec_items")
            cursor.execute("DELETE FROM ostec_mapping_results")
            cursor.execute("DELETE FROM ostec_sessions")
            
            conn.commit()
            conn.close()
            
            print("🗑️ Все данные OSTEC очищены")
            
        except Exception as e:
            print(f"❌ Ошибка очистки данных OSTEC: {e}")
    
    def get_database_status(self) -> str:
        """Получение статуса базы данных OSTEC"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Считаем сессии OSTEC
            cursor.execute('SELECT COUNT(*) FROM ostec_sessions')
            sessions_count = cursor.fetchone()[0]
            
            # Считаем общее количество элементов OSTEC
            cursor.execute('SELECT COUNT(*) FROM ostec_items')
            items_count = cursor.fetchone()[0]
            
            # Считаем результаты маппинга OSTEC
            cursor.execute('SELECT COUNT(*) FROM ostec_mapping_results')
            mappings_count = cursor.fetchone()[0]
            
            # Последняя активная сессия OSTEC
            cursor.execute('''
                SELECT session_id, source_type, total_items, updated_at 
                FROM ostec_sessions 
                WHERE status = 'active' 
                ORDER BY updated_at DESC 
                LIMIT 1
            ''')
            
            last_session = cursor.fetchone()
            conn.close()
            
            status = f"📊 СТАТУС БД OSTEC:\n"
            status += f"🗄️ Файл: {self.db_path}\n"
            status += f"📁 Сессий: {sessions_count}\n"
            status += f"📋 Позиций OSTEC: {items_count}\n"
            status += f"🎯 Маппингов: {mappings_count}\n"
            
            if last_session:
                session_id, total_items, updated_at = last_session
                status += f"🔄 Последняя сессия: {session_id}\n"
                status += f"📊 Элементов в сессии: {total_items}\n"
                status += f"⏰ Обновлено: {updated_at}\n"
            else:
                status += "❌ Активных сессий нет\n"
            
            return status
            
        except Exception as e:
            return f"❌ Ошибка получения статуса БД: {e}"
