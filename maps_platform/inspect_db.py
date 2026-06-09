import sqlite3
import os

def inspect_db():
    db_path = "maps.db"
    if not os.path.exists(db_path):
        print(f"Database file '{db_path}' not found. Make sure you run migrations first or check the path.")
        return
        
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [t[0] for t in cursor.fetchall() if not t[0].startswith("sqlite_")]
        
        if not tables:
            print("No tables found in the database.")
            return
            
        print("=" * 60)
        print(f"Database: {db_path} - Inspection Report")
        print("=" * 60)
        
        for table in tables:
            print(f"\n[Table: {table}]")
            # Get columns info
            cursor.execute(f"PRAGMA table_info({table});")
            columns = cursor.fetchall()
            col_headers = [col[1] for col in columns]
            print(f"  Schema: {', '.join([f'{col[1]} ({col[2]})' for col in columns])}")
            
            # Get rows
            cursor.execute(f"SELECT * FROM {table};")
            rows = cursor.fetchall()
            print(f"  Records (Total: {len(rows)}):")
            if not rows:
                print("    (Empty table)")
            else:
                # Print column headers
                header_line = " | ".join(col_headers)
                print(f"    {header_line}")
                print(f"    {'-' * len(header_line)}")
                for row in rows:
                    print(f"    {' | '.join(str(val) for val in row)}")
                    
        print("\n" + "=" * 60)
    except Exception as e:
        print(f"Error inspecting database: {str(e)}")
    finally:
        conn.close()

if __name__ == "__main__":
    inspect_db()
