"""
Sharding Manager для розподілу даних між 16 базами даних
на 4 вузлах PostgreSQL.

Логіка шардування:
- Останній символ UUID (hex: 0-f) визначає шард
- Кожен вузол містить 4 БД (всього 16 БД)
- Локації зберігаються в тому ж шарді, що і план подорожі
"""

import json
import uuid
import os
from typing import Dict, Optional, Generator
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool


class ShardingManager:
    """Менеджер шардування з connection pool для кожного шарду"""
    
    def __init__(self, mapping_file: str, db_user: str, db_password: str):
        self.mapping_file = mapping_file
        self.db_user = db_user
        self.db_password = db_password
        self._engines: Dict[str, any] = {}
        self._session_factories: Dict[str, sessionmaker] = {}
        self._mapping = None
        self._mapping_version = 0
        self._load_mapping()
    
    def _load_mapping(self):
        """Завантажує mapping з файлу"""
        with open(self.mapping_file, 'r') as f:
            self._mapping = json.load(f)
            self._mapping_version = self._mapping.get('version', 0)
        self._init_engines()
    
    def reload_mapping(self):
        """Перечитує mapping файл (для ре-балансування)"""
        old_version = self._mapping_version
        self._load_mapping()
        if self._mapping_version != old_version:
            print(f"Mapping reloaded: v{old_version} -> v{self._mapping_version}")
    
    def _init_engines(self):
        """Ініціалізує connection pools для всіх шардів"""
        for shard_key, shard_config in self._mapping['shards'].items():
            if shard_key not in self._engines:
                url = self._build_connection_url(shard_config)
                engine = create_engine(
                    url,
                    poolclass=QueuePool,
                    pool_size=5,
                    max_overflow=10,
                    pool_pre_ping=True,
                    pool_recycle=3600
                )
                self._engines[shard_key] = engine
                self._session_factories[shard_key] = sessionmaker(
                    autocommit=False, 
                    autoflush=False, 
                    bind=engine
                )
    
    def _build_connection_url(self, shard_config: dict) -> str:
        """Створює URL підключення для шарду"""
        host = shard_config['host']
        port = shard_config['port']
        database = shard_config['database']
        return f"postgresql://{self.db_user}:{self.db_password}@{host}:{port}/{database}"
    
    @staticmethod
    def get_shard_key(plan_id: str) -> str:
        """
        Визначає ключ шарду за останнім символом UUID.
        
        Args:
            plan_id: UUID плану подорожі (str або UUID)
            
        Returns:
            Hex символ (0-f) - ключ шарду
        """
        id_str = str(plan_id).replace('-', '').lower()
        return id_str[-1]  # Останній hex символ
    
    @staticmethod
    def generate_id_for_shard(target_shard: Optional[str] = None) -> str:
        """
        Генерує UUID для заданого шарду.
        
        Args:
            target_shard: Бажаний шард (hex 0-f). Якщо None - випадковий.
            
        Returns:
            UUID рядок, який потрапить у заданий шард
        """
        if target_shard is None:
            return str(uuid.uuid4())
        
        # Генеруємо UUID і змінюємо останній символ
        base_uuid = str(uuid.uuid4())
        # UUID формат: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
        # Останній символ - це останній hex символ
        return base_uuid[:-1] + target_shard.lower()
    
    def get_session(self, plan_id: str) -> Session:
        """
        Отримує сесію для шарду за ID плану.
        
        Args:
            plan_id: UUID плану подорожі
            
        Returns:
            SQLAlchemy Session для відповідного шарду
        """
        shard_key = self.get_shard_key(plan_id)
        if shard_key not in self._session_factories:
            raise ValueError(f"Unknown shard key: {shard_key}")
        return self._session_factories[shard_key]()
    
    @contextmanager
    def session_scope(self, plan_id: str) -> Generator[Session, None, None]:
        """
        Context manager для сесії шарду.
        
        Args:
            plan_id: UUID плану подорожі
            
        Yields:
            SQLAlchemy Session
        """
        session = self.get_session(plan_id)
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
    
    def get_all_sessions(self) -> Dict[str, Session]:
        """
        Отримує сесії для всіх шардів.
        Корисно для операцій на всіх БД (наприклад, пошук).
        
        Returns:
            Dict з ключами шардів та сесіями
        """
        return {
            shard_key: factory()
            for shard_key, factory in self._session_factories.items()
        }
    
    @contextmanager
    def all_sessions_scope(self) -> Generator[Dict[str, Session], None, None]:
        """
        Context manager для сесій всіх шардів.
        Корисно для операцій на всіх БД.
        
        Yields:
            Dict з ключами шардів та сесіями
        """
        sessions = self.get_all_sessions()
        try:
            yield sessions
            for session in sessions.values():
                session.commit()
        except Exception:
            for session in sessions.values():
                session.rollback()
            raise
        finally:
            for session in sessions.values():
                session.close()
    
    def get_shard_info(self, shard_key: str) -> dict:
        """Повертає інформацію про шард"""
        return self._mapping['shards'].get(shard_key, {})
    
    def get_all_shard_keys(self) -> list:
        """Повертає список всіх ключів шардів"""
        return list(self._mapping['shards'].keys())
    
    def close_all(self):
        """Закриває всі connection pools"""
        for engine in self._engines.values():
            engine.dispose()
        self._engines.clear()
        self._session_factories.clear()


# Глобальний екземпляр (ініціалізується при старті API)
_sharding_manager: Optional[ShardingManager] = None


def get_sharding_manager() -> ShardingManager:
    """Отримує глобальний екземпляр ShardingManager"""
    global _sharding_manager
    if _sharding_manager is None:
        mapping_file = os.getenv('MAPPING_FILE', '/app/config/mapping.json')
        db_user = os.getenv('DB_USER', 'travel')
        db_password = os.getenv('DB_PASSWORD', 'travel_secret')
        _sharding_manager = ShardingManager(mapping_file, db_user, db_password)
    return _sharding_manager


def init_sharding_manager(mapping_file: str, db_user: str, db_password: str):
    """Ініціалізує глобальний ShardingManager"""
    global _sharding_manager
    _sharding_manager = ShardingManager(mapping_file, db_user, db_password)
    return _sharding_manager
