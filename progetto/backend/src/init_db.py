import mariadb, os, json, time, asyncio
from typing import Any
from server import compute_evaluation, parse_from_html, compute_evaluate_judge
import requests

def get_connection() -> Any:
    conn = None
    for i in range(60):
        try:
            conn = mariadb.connect(
                host="db",
                user="my_username",
                password="my_password",
                database="my_database",
                port=3306
            )
            print("Connessione al database stabilita con successo!")
            return conn
        except mariadb.Error as e:
            print(f"Database non pronto, attendo... ({i+1}/60) - Errore: {e}")
            time.sleep(3)
            
    if conn is None:
        raise Exception("Connessione al database fallita definitivamente dopo 3 minuti.")

conn = get_connection()
cursor = conn.cursor()

server_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.dirname(server_dir)
project_dir = backend_dir

gs_data_dir = os.path.join(project_dir, "gs_data")

print("Caricamento dei file JSON in corso...")
for filename in os.listdir(gs_data_dir):
    filepath  = os.path.join(gs_data_dir, filename)
    with open(filepath, "r", encoding="utf-8") as f:
        entries = json.load(f)
        for entry in entries:
            cursor.execute("INSERT IGNORE INTO web_resources (url, domain, title, html_text, created_at) VALUES (?, ?, ?, ?, NOW())",( entry["url"], entry["domain"], entry["title"], entry["html_text"]))
            cursor.execute("INSERT IGNORE INTO gold_standard (url, gold_text, created_at) VALUES (?, ?, NOW())", (entry["url"], entry["gold_text"]))

conn.commit()
print("Dati di base (web_resources e gold_standard) inseriti con successo.")

cursor.execute("""
    SELECT wr.url, wr.domain, wr.html_text, gs.gold_text
    FROM web_resources wr
    JOIN gold_standard gs ON wr.url = gs.url
    LEFT JOIN evaluations e ON wr.url = e.url
    WHERE e.url IS NULL
""")

rows = cursor.fetchall()
print(f"Trovati {len(rows)} documenti. Inizio fase di parsing e valutazione tramite LLM (potrebbe richiedere tempo)...")

print("Attendo che Ollama finisca di scaricare il modello...")
ollama_host = os.environ.get("OLLAMA_HOST", "http://llm_judge:11434")
modello_usato = "qwen3:4b" 

for attesa in range(60):
    try:
        res = requests.get(f"{ollama_host}/api/tags")
        if res.status_code == 200 and modello_usato in res.text:
            print("Modello LLM scaricato e pronto all'uso!")
            break
        else:
            print(f"Modello LLM in download da internet, attendo... ({attesa+1}/60)")
    except requests.exceptions.RequestException:
        print("Ollama si sta avviando, attendo...")
    time.sleep(10)

for i, (url, domain, html_text, gold_text) in enumerate(rows):
    print(f"Processando [{i+1}/{len(rows)}]: {url}")
    
    parsed_output = asyncio.run(parse_from_html(url=url, html_text=html_text))
    parsed_text = parsed_output.parsed_text

    precision, recall, f1 = compute_evaluation(parsed_text, gold_text)
    
    cursor.execute("INSERT IGNORE INTO parsed_documents (url, domain, parsed_text, created_at) VALUES (?,?,?,NOW())", (url,domain,parsed_text))    
    cursor.execute("INSERT IGNORE INTO evaluations (url, domain, f1, precision_score, recall_score) VALUES (?, ?, ?, ?, ?)", (url, domain, f1, precision, recall))

    judge_result = asyncio.run(compute_evaluate_judge(parsed_text=parsed_text, gold_text=gold_text))
    
    if judge_result is not None:
        cursor.execute("INSERT IGNORE INTO judge_evaluations (url, domain, judge_score) VALUES (?, ?, ?)", (url, domain, judge_result.judge_score))
    
    conn.commit()
    time.sleep(5)  # Piccola pausa per evitare di sovraccaricare

cursor.close()
conn.close()
print("Inizializzazione del Database completata al 100%!")