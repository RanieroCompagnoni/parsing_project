import mariadb, os, json

def get_connection():
    return mariadb.connect(
        host = "db",
        user =  "my_username",
        password = "my_password",
        database = "my_database",
        port = 3306
    )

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
            cursor.execute("INSERT INTO web_resources (url, domain, title, html_text, created_at) VALUES (?, ?, ?, ?, NOW())",( entry["url"], entry["domain"], entry["title"], entry["html_text"]))
            cursor.execute("INSERT INTO gold_standard (url, gold_text, created_at) VALUES (?, ?, NOW())", (entry["url"], entry["gold_text"]))

conn.commit()

cursor.close()
conn.close()