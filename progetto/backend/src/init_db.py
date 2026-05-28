import mariadb, os, json, time, asyncio
from typing import Any
from server import compute_evaluation, parse_from_html, compute_evaluate_judge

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

cursor.execute("""
    SELECT wr.url, wr.domain, wr.html_text, gs.gold_text
    FROM web_resources wr
    JOIN gold_standard gs ON wr.url = gs.url
""")

rows = cursor.fetchall()

for url, domain, html_text, gold_text in rows:

    parsed_output = asyncio.run(parse_from_html(url=url, html_text=html_text))
    parsed_text = parsed_output.parsed_text
    precision, recall, f1 = compute_evaluation(parsed_text, gold_text)
    cursor.execute("INSERT IGNORE INTO parsed_documents (url, domain, parsed_text, created_at) VALUES (?,?,?,NOW())", (url,domain,parsed_text))

    cursor.execute("INSERT IGNORE INTO evaluations (url, domain, f1, precision_score, recall_score, created_at) VALUES (?, ?, ?, ?, ?, NOW())", (url,domain,f1,precision,recall))

    judge_result = asyncio.run(compute_evaluate_judge(parsed_text=parsed_text, gold_text=gold_text))
    cursor.execute("INSERT IGNORE INTO judge_evaluations (url,domain,judge_score, created_at) VALUES (?, ?, ?, NOW())", (url, domain, judge_result.judge_score))
cursor.close()
conn.close()