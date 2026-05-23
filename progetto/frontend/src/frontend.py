from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests
import os

app=FastAPI(title="Frontend")
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) #ottiene il percorso della directory in cui si trova frontend.py
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static") #cartella static nella stessa directory di frontend.py. Li ci saranno i file css
templates=Jinja2Templates(directory=os.path.join(BASE_DIR, "templates")) #cartella templates nella stessa directory di frontend.py. Li ci saranno i file html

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
    parsed_output = None
    gs_data = None
    metrics = None
    llm_judge = None
    error_message = None
    
    try:
        response = requests.get(f"{BACKEND_URL}/parse", params={"url": url})
        
        if response.status_code==200:
            parsed_output = response.json()
            gs_response = requests.get(f"{BACKEND_URL}/gold_standard", params={"url": url})
            
            if gs_response.status_code==200:
                gs_data = gs_response.json()
                eval_payload = {
                    "parsed_text": parsed_output["parsed_text"],
                    "gold_text": gs_data["gold_text"]
                }
                
                eval_response = requests.post(f"{BACKEND_URL}/evaluate", json=eval_payload)
                if eval_response.status_code==200:
                    metrics = eval_response.json().get("token_level_eval")
                    
                judge_response = requests.post(f"{BACKEND_URL}/evaluate_judge", json=eval_payload)
                if judge_response.status_code==200:
                    judge_data = judge_response.json()
                    llm_judge = {
                        "score": judge_data.get("judge_score"),
                        "feedback": judge_data.get("judge_feedback")
                    }
        else:
            error_message = response.json().get("detail", "Errore sconosciuto dal backend")
            
    except Exception as e:
        error_message = f"Errrore di connessione al backend: {str(e)}"
        
    mock_gs_urls = []
    
    return templates.TemplateResponse(
        request=request,
        name="tester.html",
        context={
            "parsed_output": parsed_output,
            "gs_data": gs_data,
            "metrics": metrics,
            "error_message": error_message,
            "llm_judge": llm_judge,
            "url": url,
            "gs_urls_list": mock_gs_urls
        }
    )
    #MOMENTANEO
@app.get("/gold-standard", response_class=HTMLResponse)
async def gold_standard_get(request: Request):
    try:
        response = requests.get(f"{BACKEND_URL}/domains")
        domains = response.json().get("domains", [])
    except:
        domains = []

    return templates.TemplateResponse(
        request=request,
        name="gold_standard.html",
        context={
            "domains": domains,
            "gs_urls": [],
            "downloaded_html": None
        }
    )

@app.post("/gold-standard/fetch", response_class=HTMLResponse)
async def gold_standard_fetch(request: Request, url: str = Form(...), domain: str = Form(...)):
    
    try:
        dom_response = requests.get(f"{BACKEND_URL}/domains")
        domains = dom_response.json().get("domains", [])
    except:
        domains = []
        
    downloaded_html = "Errore durante il download dell'HTML dal web."
    try:
        parse_response = requests.get(f"{BACKEND_URL}/parse", params={"url": url})
        if parse_response.status_code == 200:
            downloaded_html = parse_response.json().get("html_text", "Nessun HTML restituito.")
    except:
        pass
    
    gs_urls = []
    try:
        gs_response = requests.get(f"{BACKEND_URL}/full_gold_standard", params={"domain": domain})
        if gs_response.status_code == 200:
            entries = gs_response.json().get("gold_standard", [])
            gs_urls = [entry["url"] for entry in entries]
    except:
        pass

    return templates.TemplateResponse(
        request=request,
        name="gold_standard.html",
        context={
            "domains": domains,
            "gs_urls": gs_urls,
            "url": url,
            "selected_domain": domain,
            "downloaded_html": downloaded_html
        }
    )
    
class GoldStandardSaveInput(BaseModel):
    domain: str
    url: str
    html_text: str
    gold_text: str

@app.post("/gold-standard/save")
async def gold_standard_save(payload: GoldStandardSaveInput):
    # Questo è il payload pronto da spedire al backend 
    backend_payload = {
        "url": payload.url,
        "domain": payload.domain,
        "html_text": payload.html_text,
        "gold_text": payload.gold_text
    }
    
    try:
        # Quando il backend gestirà l'inserimento nel database, scommento queste righe:
        # response = requests.post(f"{BACKEND_URL}/gold_standard", json=backend_payload)
        # if response.status_code != 200:
        #     raise HTTPException(status_code=500, detail="Errore di salvataggio nel DB")
        
        # Per ora simulo il successo
        print(f"DEBUG - Ricevuto salvataggio dal frontend per URL: {payload.url}")
        return {"status": "success"}
        
    except Exception as e:
        return {"status": "error", "message": str(e)}
    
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