#!/usr/bin/env python3
"""
CLI інструмент для виконання DDL/DML скриптів на всіх 16 шардах.

Використання:
    python shard_cli.py apply <script.sql>     - застосувати скрипт на всіх шардах
    python shard_cli.py status                  - перевірити статус всіх шардів
    python shard_cli.py query <sql>             - виконати запит на всіх шардах

Особливості:
    - Атомарне виконання: commit тільки якщо на всіх 16 БД успішно
    - Rollback при будь-якій помилці
    - Детальне логування
"""

import argparse
import json
import sys
import os
from typing import Dict, List, Tuple
import psycopg2
from psycopg2 import sql
from contextlib import contextmanager


class ShardCLI:
    """CLI для управління шардами"""
    
    def __init__(self, mapping_file: str, db_user: str, db_password: str):
        self.db_user = db_user
        self.db_password = db_password
        self._load_mapping(mapping_file)
        self._connections: Dict[str, psycopg2.extensions.connection] = {}
    
    def _load_mapping(self, mapping_file: str):
        """Завантажує mapping з файлу"""
        with open(mapping_file, 'r') as f:
            self._mapping = json.load(f)
    
    def _get_connection_params(self, shard_key: str, use_external: bool = True) -> dict:
        """Отримує параметри підключення для шарду"""
        shard = self._mapping['shards'][shard_key]
        
        # Знаходимо вузол для отримання external_port
        node_name = shard['host']
        node = self._mapping['nodes'].get(node_name, {})
        
        port = node.get('external_port', shard['port']) if use_external else shard['port']
        host = 'localhost' if use_external else shard['host']
        
        return {
            'host': host,
            'port': port,
            'database': shard['database'],
            'user': self.db_user,
            'password': self.db_password
        }
    
    def connect_all(self, use_external: bool = True) -> bool:
        """Встановлює з'єднання з усіма шардами"""
        print(f"Connecting to {len(self._mapping['shards'])} shards...")
        
        for shard_key in self._mapping['shards'].keys():
            try:
                params = self._get_connection_params(shard_key, use_external)
                conn = psycopg2.connect(**params)
                conn.autocommit = False  # Для транзакційності
                self._connections[shard_key] = conn
                print(f"  ✓ Shard {shard_key} ({params['database']}@{params['host']}:{params['port']})")
            except Exception as e:
                print(f"  ✗ Shard {shard_key}: {e}")
                self.close_all()
                return False
        
        print(f"Connected to all {len(self._connections)} shards")
        return True
    
    def close_all(self):
        """Закриває всі з'єднання"""
        for conn in self._connections.values():
            try:
                conn.close()
            except:
                pass
        self._connections.clear()
    
    def commit_all(self):
        """Commit на всіх шардах"""
        for shard_key, conn in self._connections.items():
            conn.commit()
            print(f"  ✓ Committed shard {shard_key}")
    
    def rollback_all(self):
        """Rollback на всіх шардах"""
        for shard_key, conn in self._connections.items():
            try:
                conn.rollback()
                print(f"  ↩ Rolled back shard {shard_key}")
            except:
                pass
    
    def apply_script(self, script_path: str, use_external: bool = True) -> bool:
        """
        Застосовує SQL скрипт на всіх шардах атомарно.
        
        Commit тільки якщо на всіх 16 БД виконалось успішно.
        При будь-якій помилці - rollback на всіх.
        """
        print(f"\n{'='*60}")
        print(f"Applying script: {script_path}")
        print(f"{'='*60}")
        
        # Читаємо скрипт
        try:
            with open(script_path, 'r', encoding='utf-8') as f:
                script_content = f.read()
        except Exception as e:
            print(f"Error reading script: {e}")
            return False
        
        print(f"Script size: {len(script_content)} bytes")
        
        # Підключаємось до всіх шардів
        if not self.connect_all(use_external):
            return False
        
        # Виконуємо скрипт на кожному шарді
        errors: List[Tuple[str, str]] = []
        
        print(f"\nExecuting script on all shards...")
        for shard_key, conn in self._connections.items():
            try:
                cursor = conn.cursor()
                cursor.execute(script_content)
                cursor.close()
                print(f"  ✓ Executed on shard {shard_key}")
            except Exception as e:
                errors.append((shard_key, str(e)))
                print(f"  ✗ Error on shard {shard_key}: {e}")
        
        # Якщо є помилки - rollback на всіх
        if errors:
            print(f"\n{'='*60}")
            print(f"ERRORS DETECTED! Rolling back all shards...")
            print(f"{'='*60}")
            self.rollback_all()
            self.close_all()
            
            print(f"\nFailed shards:")
            for shard_key, error in errors:
                print(f"  • {shard_key}: {error}")
            
            return False
        
        # Commit на всіх шардах
        print(f"\n{'='*60}")
        print(f"All shards executed successfully. Committing...")
        print(f"{'='*60}")
        self.commit_all()
        self.close_all()
        
        print(f"\n✓ Script applied successfully to all {len(self._mapping['shards'])} shards")
        return True
    
    def execute_query(self, query: str, use_external: bool = True) -> Dict[str, List]:
        """Виконує запит на всіх шардах і повертає результати"""
        print(f"\n{'='*60}")
        print(f"Executing query on all shards")
        print(f"{'='*60}")
        print(f"Query: {query[:100]}{'...' if len(query) > 100 else ''}")
        
        if not self.connect_all(use_external):
            return {}
        
        results = {}
        
        for shard_key, conn in self._connections.items():
            try:
                cursor = conn.cursor()
                cursor.execute(query)
                
                # Перевіряємо чи є результати
                if cursor.description:
                    columns = [desc[0] for desc in cursor.description]
                    rows = cursor.fetchall()
                    results[shard_key] = {
                        'columns': columns,
                        'rows': rows,
                        'count': len(rows)
                    }
                    print(f"  ✓ Shard {shard_key}: {len(rows)} rows")
                else:
                    results[shard_key] = {'affected': cursor.rowcount}
                    print(f"  ✓ Shard {shard_key}: {cursor.rowcount} rows affected")
                
                cursor.close()
            except Exception as e:
                results[shard_key] = {'error': str(e)}
                print(f"  ✗ Shard {shard_key}: {e}")
        
        self.rollback_all()  # Не комітимо SELECT запити
        self.close_all()
        
        return results
    
    def check_status(self, use_external: bool = True) -> bool:
        """Перевіряє статус всіх шардів"""
        print(f"\n{'='*60}")
        print(f"Checking status of all shards")
        print(f"{'='*60}")
        
        if not self.connect_all(use_external):
            return False
        
        print(f"\nQuerying table counts...")
        
        for shard_key, conn in self._connections.items():
            try:
                cursor = conn.cursor()
                
                # Отримуємо кількість записів у таблицях
                cursor.execute("""
                    SELECT 
                        (SELECT COUNT(*) FROM travel_plans) as plans,
                        (SELECT COUNT(*) FROM locations) as locations
                """)
                plans, locations = cursor.fetchone()
                
                shard_info = self._mapping['shards'][shard_key]
                print(f"  Shard {shard_key} ({shard_info['database']}): "
                      f"{plans} plans, {locations} locations")
                
                cursor.close()
            except Exception as e:
                print(f"  Shard {shard_key}: Error - {e}")
        
        self.close_all()
        return True


def main():
    parser = argparse.ArgumentParser(
        description='CLI tool for managing sharded PostgreSQL databases',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s apply migrations/001_add_column.sql
  %(prog)s status
  %(prog)s query "SELECT COUNT(*) FROM travel_plans"
  %(prog)s query "SELECT * FROM travel_plans LIMIT 5"
        """
    )
    
    parser.add_argument(
        'command',
        choices=['apply', 'status', 'query'],
        help='Command to execute'
    )
    parser.add_argument(
        'argument',
        nargs='?',
        help='Script path (for apply) or SQL query (for query)'
    )
    parser.add_argument(
        '--mapping', '-m',
        default='config/mapping.json',
        help='Path to mapping.json file (default: config/mapping.json)'
    )
    parser.add_argument(
        '--user', '-u',
        default=os.getenv('DB_USER', 'travel'),
        help='Database user (default: from DB_USER env or "travel")'
    )
    parser.add_argument(
        '--password', '-p',
        default=os.getenv('DB_PASSWORD', 'travel_secret'),
        help='Database password (default: from DB_PASSWORD env)'
    )
    parser.add_argument(
        '--internal',
        action='store_true',
        help='Use internal Docker ports (for running inside Docker network)'
    )
    
    args = parser.parse_args()
    
    # Перевіряємо наявність mapping файлу
    if not os.path.exists(args.mapping):
        print(f"Error: Mapping file not found: {args.mapping}")
        sys.exit(1)
    
    cli = ShardCLI(args.mapping, args.user, args.password)
    use_external = not args.internal
    
    if args.command == 'apply':
        if not args.argument:
            print("Error: Script path required for 'apply' command")
            sys.exit(1)
        
        if not os.path.exists(args.argument):
            print(f"Error: Script file not found: {args.argument}")
            sys.exit(1)
        
        success = cli.apply_script(args.argument, use_external)
        sys.exit(0 if success else 1)
    
    elif args.command == 'status':
        success = cli.check_status(use_external)
        sys.exit(0 if success else 1)
    
    elif args.command == 'query':
        if not args.argument:
            print("Error: SQL query required for 'query' command")
            sys.exit(1)
        
        results = cli.execute_query(args.argument, use_external)
        
        # Виводимо детальні результати
        print(f"\n{'='*60}")
        print("Results:")
        print(f"{'='*60}")
        
        total_rows = 0
        for shard_key, result in sorted(results.items()):
            if 'error' in result:
                print(f"\nShard {shard_key}: ERROR - {result['error']}")
            elif 'rows' in result:
                print(f"\nShard {shard_key} ({result['count']} rows):")
                if result['rows']:
                    # Виводимо заголовки
                    print(f"  {' | '.join(result['columns'])}")
                    print(f"  {'-' * 40}")
                    # Виводимо до 5 рядків
                    for row in result['rows'][:5]:
                        print(f"  {' | '.join(str(v) for v in row)}")
                    if result['count'] > 5:
                        print(f"  ... and {result['count'] - 5} more rows")
                total_rows += result['count']
            else:
                print(f"\nShard {shard_key}: {result.get('affected', 0)} rows affected")
        
        print(f"\nTotal rows across all shards: {total_rows}")


if __name__ == '__main__':
    main()
