from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import requests

app=FastAPI(title="Frontend")
app.mount("/static", StaticFiles(directory="static"), name="static") #cartella static nella stessa directory di frontend.py. Li ci saranno i file css
templates=Jinja2Templates(directory="templates") #cartella templates nella stessa directory di frontend.py. Li ci saranno i file html

BACKEND_URL = "http://backend:8000" #url del backend sulla rete docker

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    status = {"backend": False, "db" : False, "ollama": False}
    supported_domains = []
    error_message = None
    
    try: #prova a fare una richiesta al backend per ottenere i domini supportati
        response = requests.get(f"{BACKEND_URL}/domains")
        if response.status_code == 200:
            status["backend"] = True
            supported_domains = response.json().get("domains", [])
            status["db"] = True #MOMENTANEO, se il backend risponde assumiamo che anche il db sia operativo. In futuro si potrebbe aggiungere un endpoint specifico per verificare lo stato del db
            status["ollama"] = True #MOMENTANEO, se il backend risponde assumiamo che anche ollama sia operativo. In futuro si potrebbe aggiungere un endpoint specifico per verificare lo stato di ollama
    except requests.exceptions.RequestException as e:
        error_message = "Impossibile connettersi al backend. Assicurati che i container Docker siano in esecuzione."
        print(f"Errore nella richiesta al backend: {e}")
    
    return templates.TemplateResponse( #passa lo stato dei servizi e i domini supportati al template index.html e renderizza la pagina
        request=request,
        name="index.html",
        context={
            "status": status,
            "supported_domains": supported_domains,
            "error_message": error_message
        }
    )
    
@app.get("/tester", response_class=HTMLResponse)
async def tester_get(request: Request):
    try:
        response = requests.get(f"{BACKEND_URL}/domains")
        domains = response.json().get("domains", [])
    except:
        domains = []
    
    return templates.TemplateResponse(
        request=request,
        name="tester.html",
        context={
            "domains": domains,
            "parsed_output": None,
        }
    )

@app.post("/tester", response_class=HTMLResponse)
async def tester_post(request: Request, url: str = Form(...), mode: str = Form(...)):
    """
    parsed_output = None
    gs_data = None
    metrics = None
    error_message = None
    
    try:
        response = requests.get(f"{BACKEND_URL}/parse", params={"url": url})
        if response.status_code==200:
            parsed_output = response.json()
            gs_response = requests.get(f"{BACKEND_URL}/gold_standard", params={"url": url})
            if gs_response.status_code==200:
                gs_data = gs_response.json()
                eval_response = requests.post(f"{BACKEND_URL}/evaluate", json={
                    "parsed_text": parsed_output["parsed_text"],
                    "gold_text": gs_data["gold_text"]
                })
                if eval_response.status_code==200:
                    metrics = eval_response.json().get("token_level_eval")
        else:
            error_message = response.json().get("detail", "Errore sconosciuto dal backend")
    except Exception as e:
        error_message = f"Errrore di connessione al backend: {str(e)}"
    """ #Per ora, invece di fare le chiamate al backend, simulo i dati per poter testare il frontend senza dover avviare anche il backend. In futuro, quando il backend sarà pronto, si potranno decommentare le righe sopra e rimuovere i dati simulati qui sotto.
    parsed_output = {
        "html_raw": "<!DOCTYPE html>\n<html>\n<head><title>Esempio</title></head>\n<body>\n  <nav>Home | Contatti</nav>\n  <article>\n    <h1>Intelligenza Artificiale</h1>\n    <p>Questo è un paragrafo estratto correttamente.</p>\n  </article>\n  <footer>Copyright 2026</footer>\n</body>\n</html>",
        "parsed_text": "# Intelligenza Artificiale\n\nQuesto è un paragrafo estratto correttamente."
    }
    
    metrics = {
        "precision": 0.95,
        "recall": 0.88,
        "f1": 0.91
    }
    
    llm_judge = {
        "score": 4,
        "feedback": "Ottima estrazione. Hai rimosso correttamente il menu di navigazione, ma ricordati di filtrare anche i link nel footer."
    }

    gs_data = {"gold_text": "Testo finto"}
    error_message = None
    return templates.TemplateResponse(
        request=request,
        name="tester.html",
        context={
            "parsed_output": parsed_output,
            "gs_data": gs_data,
            "metrics": metrics,
            "error_message": error_message,
            "llm_judge": llm_judge,
            "url": url
        }
    )
    #MOMENTANEO
@app.get("/gold-standard", response_class=HTMLResponse)
async def gold_standard_get(request: Request):
    try:
        response = requests.get(f"{BACKEND_URL}/domains")
        domains = response.json().get("domains", [])
    except:
        domains = ["wikipedia.org", "ilpost.it"]
    mock_gs_urls = [
        "https://it.wikipedia.org/wiki/Intelligenza_artificiale",
        "https://it.wikipedia.org/wiki/Apprendimento_automatico",
        "https://it.wikipedia.org/wiki/Reti_neurali_artificiali"
    ]

    return templates.TemplateResponse(
        request=request,
        name="gold_standard.html",
        context={
            "domains": domains,
            "gs_urls": mock_gs_urls,
            "downloaded_html": None
        }
    )

@app.post("/gold-standard/fetch", response_class=HTMLResponse)
async def gold_standard_fetch(request: Request, url: str = Form(...), domain: str = Form(...)):
    mock_html = f"<!DOCTYPE html>\n<html>\n<body>\n<h1>Contenuto di {url}</h1>\n<p>Esempio di testo scaricato per il dominio {domain}...</p>\n</body>\n</html>"
    domains = ["wikipedia.org", "ilpost.it"]
    mock_gs_urls = ["https://it.wikipedia.org/wiki/Intelligenza_artificiale"]

    return templates.TemplateResponse(
        request=request,
        name="gold_standard.html",
        context={
            "domains": domains,
            "gs_urls": mock_gs_urls,
            "url": url,
            "selected_domain": domain,
            "downloaded_html": mock_html
        }
    )
#MOMENTANEO
@app.get("/stats", response_class=HTMLResponse)
async def stats_get(request: Request):
    mock_stats = [
        {"domain": "it.wikipedia.org", "count_web": 50, "count_gs": 45, "f1_avg": 0.92, "precision_avg": 0.94, "recall_avg": 0.90, "score_avg": 4.8},
        {"domain": "reddit.com", "count_web": 40, "count_gs": 28, "f1_avg": 0.75, "precision_avg": 0.80, "recall_avg": 0.71, "score_avg": 3.2},
        {"domain": "stackoverflow.com", "count_web": 35, "count_gs": 32, "f1_avg": 0.88, "precision_avg": 0.90, "recall_avg": 0.86, "score_avg": 4.5},
        {"domain": "arxiv.org", "count_web": 20, "count_gs": 15, "f1_avg": 0.94, "precision_avg": 0.95, "recall_avg": 0.93, "score_avg": 4.9},
    ]

    global_stats = {
        "total_web": sum(s["count_web"] for s in mock_stats),
        "total_gs": sum(s["count_gs"] for s in mock_stats),
        "avg_f1": sum(s["f1_avg"] for s in mock_stats) / len(mock_stats),
        "total_domains": len(mock_stats)
    }

    return templates.TemplateResponse(
        request=request,
        name="stats.html",
        context={
            "stats": mock_stats,
            "global": global_stats
        }
    )