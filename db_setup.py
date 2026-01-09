"""
Database Setup Script for Content System

Creates PostgreSQL database and initializes schema for approval system.

Usage:
    python db_setup.py [--host HOST] [--port PORT] [--user USER] [--password PASSWORD]
"""

import argparse
import sys
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT


def create_database(host, port, user, password, dbname='content_system'):
    """Create database if it doesn't exist"""
    try:
        # Connect to PostgreSQL server (default postgres database)
        conn = psycopg2.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database='postgres'
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        
        cursor = conn.cursor()
        
        # Check if database exists
        cursor.execute(f"SELECT 1 FROM pg_database WHERE datname = '{dbname}'")
        exists = cursor.fetchone()
        
        if not exists:
            cursor.execute(f"CREATE DATABASE {dbname}")
            print(f"[OK] Database '{dbname}' created successfully")
        else:
            print(f"[INFO] Database '{dbname}' already exists")
        
        cursor.close()
        conn.close()
        
        return True
        
    except Exception as e:
        print(f"[ERROR] Failed to create database: {e}")
        return False


def initialize_schema(host, port, user, password, dbname='content_system'):
    """Initialize approval tables"""
    try:
        conn = psycopg2.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=dbname
        )
        
        cursor = conn.cursor()
        
        # Create approvals table
        schema_sql = """
        CREATE TABLE IF NOT EXISTS approvals (
            id SERIAL PRIMARY KEY,
            run_id VARCHAR(8) NOT NULL,
            content_type VARCHAR(50) NOT NULL,
            content_preview TEXT NOT NULL,
            full_content JSONB NOT NULL,
            status VARCHAR(20) NOT NULL,
            requested_at TIMESTAMP NOT NULL,
            responded_at TIMESTAMP,
            approver VARCHAR(100),
            notes TEXT,
            expires_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE INDEX IF NOT EXISTS idx_approvals_run_id ON approvals(run_id);
        CREATE INDEX IF NOT EXISTS idx_approvals_status ON approvals(status);
        CREATE INDEX IF NOT EXISTS idx_approvals_requested_at ON approvals(requested_at DESC);
        """
        
        cursor.execute(schema_sql)
        conn.commit()
        
        print("[OK] Schema initialized successfully")
        print("   - approvals table created")
        print("   - indexes created (run_id, status, requested_at)")
        
        cursor.close()
        conn.close()
        
        return True
        
    except Exception as e:
        print(f"[ERROR] Failed to initialize schema: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description='Setup PostgreSQL database for content system')
    parser.add_argument('--host', default='localhost', help='PostgreSQL host (default: localhost)')
    parser.add_argument('--port', default='5432', help='PostgreSQL port (default: 5432)')
    parser.add_argument('--user', default='postgres', help='PostgreSQL user (default: postgres)')
    parser.add_argument('--password', default='', help='PostgreSQL password')
    parser.add_argument('--dbname', default='content_system', help='Database name (default: content_system)')
    
    args = parser.parse_args()
    
    print(" Starting database setup...")
    print(f"   Host: {args.host}")
    print(f"   Port: {args.port}")
    print(f"   User: {args.user}")
    print(f"   Database: {args.dbname}")
    print()
    
    # Create database
    if not create_database(args.host, args.port, args.user, args.password, args.dbname):
        sys.exit(1)
    
    # Initialize schema
    if not initialize_schema(args.host, args.port, args.user, args.password, args.dbname):
        sys.exit(1)
    
    print()
    print("[OK] Database setup complete!")
    print()
    print("Set environment variables:")
    print(f"   export PG_HOST={args.host}")
    print(f"   export PG_PORT={args.port}")
    print(f"   export PG_DATABASE={args.dbname}")
    print(f"   export PG_USER={args.user}")
    print(f"   export PG_PASSWORD=<your_password>")
    print()
    print("Or create a .env file with these values")


if __name__ == '__main__':
    main()
