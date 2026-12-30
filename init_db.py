"""
MediStock Database Initialization & Seeding Script
Reads database.sql and executes queries on MySQL
"""

import sys
import re
import pymysql
from werkzeug.security import generate_password_hash
from config import Config

def init_database(reset=True):
    print("=" * 65)
    print(" MEDISTOCK: Database Initialization")
    print(f" Target Host: {Config.DB_HOST}:{Config.DB_PORT}")
    print(f" Target Database: {Config.DB_NAME}")
    print("=" * 65)
    
    try:
        # Step 1: Connect to MySQL server without selecting DB
        print("\n[1/4] Connecting to MySQL server...")
        conn = pymysql.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            charset='utf8mb4',
            autocommit=True
        )
        cursor = conn.cursor()
        print(" -> Connected to MySQL successfully.")
        
        # Step 2: Create database if it does not exist
        print(f"\n[2/4] Ensuring database '{Config.DB_NAME}' exists...")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
        cursor.execute(f"USE `{Config.DB_NAME}`;")
        print(f" -> Using database '{Config.DB_NAME}'.")
        
        # Step 3: Read and execute database.sql
        print("\n[3/4] Reading database.sql and executing DDL/DML statements...")
        with open("database.sql", "r", encoding="utf-8") as f:
            sql_script = f.read()
            
        # Remove comments and split by semicolon
        # We need to split queries while ignoring semicolons inside strings
        # A simple SQL parser for statements:
        statements = []
        current_stmt = []
        in_string = False
        string_char = ''
        
        lines = sql_script.splitlines()
        clean_lines = []
        for line in lines:
            line_strip = line.strip()
            if line_strip.startswith('--') or line_strip.startswith('/*'):
                continue
            clean_lines.append(line)
        cleaned_content = "\n".join(clean_lines)
        
        # Split by ';'
        raw_statements = [s.strip() for s in cleaned_content.split(';') if s.strip()]
        
        executed_count = 0
        for stmt in raw_statements:
            # Skip USE or CREATE DATABASE since we already handled them
            if stmt.upper().startswith("CREATE DATABASE") or stmt.upper().startswith("USE "):
                continue
            cursor.execute(stmt)
            executed_count += 1
            
        print(f" -> Successfully executed {executed_count} SQL statements from database.sql.")
        
        # Step 4: Verify tables and records
        print("\n[4/4] Verifying created tables and demonstration records...")
        cursor.execute("SHOW TABLES;")
        tables = [row[0] for row in cursor.fetchall()]
        print(f" -> Tables in '{Config.DB_NAME}': {', '.join(tables)}")
        
        cursor.execute("SELECT COUNT(*) FROM medicines;")
        med_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM medicine_batches;")
        batch_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM users;")
        user_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM stock_movements;")
        movement_count = cursor.fetchone()[0]
        
        print(f" -> Verified counts:")
        print(f"    - Administrators: {user_count} (Default: username 'admin', password 'admin123')")
        print(f"    - Medicines: {med_count}")
        print(f"    - Batches: {batch_count}")
        print(f"    - Stock Movement Logs: {movement_count}")
        
        cursor.close()
        conn.close()
        
        print("\n" + "=" * 65)
        print(" DATABASE INITIALIZATION COMPLETED SUCCESSFULLY! ")
        print("=" * 65)
        return True
        
    except pymysql.MySQLError as e:
        print(f"\n[ERROR] MySQL Error encountered: {e}")
        print("\nTroubleshooting tips:")
        print("1. Is MySQL server running? (Start XAMPP MySQL or MySQL Windows Service)")
        print("2. Check host, port, user, and password in .env or config.py")
        print("3. By default, XAMPP uses user='root' with an empty password '' on port 3306")
        return False
    except Exception as e:
        print(f"\n[ERROR] An unexpected error occurred: {e}")
        return False

if __name__ == '__main__':
    success = init_database()
    if not success:
        sys.exit(1)

