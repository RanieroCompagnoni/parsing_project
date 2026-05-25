import mariadb, os, json, time
from typing import Any

def get_connection()->Any:
    conn = None
    for i in range(20):
        try:
            conn= mariadb.connect(
                host = "db",
                user =  "my_username",
                password = "my_password",
                database = "my_database",
                port = 3306
            )
            return conn
        except mariadb.Error:
            time.sleep(3)
    if conn is None:
        raise Exception("Connessione al database fallita")


conn = get_connection()
cursor = conn.cursor()

server_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.dirname(server_dir)
project_dir = backend_dir

gs_data_dir = os.path.join(project_dir, "gs_data")

for filename in os.listdir(gs_data_dir):
    filepath  = os.path.join(gs_data_dir, filename)
    with open(filepath, "r", encoding="utf-8") as f:
        entries = json.load(f)
        for entry in entries:
            cursor.execute("INSERT IGNORE INTO web_resources (url, domain, title, html_text, created_at) VALUES (?, ?, ?, ?, NOW())",( entry["url"], entry["domain"], entry["title"], entry["html_text"]))
            cursor.execute("INSERT IGNORE INTO gold_standard (url, gold_text, created_at) VALUES (?, ?, NOW())", (entry["url"], entry["gold_text"]))

conn.commit()

cursor.close()
conn.close()