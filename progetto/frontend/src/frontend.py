from fastapi import FastAPI, Request, Form, HTTPException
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
    
    try:
        status_response = requests.get(f"{BACKEND_URL}/status")
        if status_response.status_code == 200:
            real_status = status_response.json()
            status["backend"] = True if real_status.get("backend") == "ok" else False
            status["db"] = True if real_status.get("database") == "ok" else False
            status["ollama"] = True if real_status.get("ollama") == "ok" else False

        dom_response = requests.get(f"{BACKEND_URL}/domains")
        if dom_response.status_code == 200:
            supported_domains = dom_response.json().get("domains", [])
            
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
        is_local = (mode == "local")
        parse_payload = {"url": url, "local": is_local}
        response = requests.post(f"{BACKEND_URL}/parse", json=parse_payload)
        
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
        parse_payload = {"url": url, "local": False}
        parse_response = requests.post(f"{BACKEND_URL}/parse", json=parse_payload)
        if parse_response.status_code == 200:
            downloaded_html = parse_response.json().get("html_text", "Nessun HTML restituito.")
    except Exception as e:
        print(f"Errore parse: {e}")
    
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
    try:
        res_web = requests.post(
            f"{BACKEND_URL}/add_web_resource",
            json={"url": payload.url, "html_text": payload.html_text}
        )
        if res_web.status_code != 200 or res_web.json().get("status") == "error":
            raise HTTPException(status_code=500, detail="Errore di salvataggio della risorsa web")
        
        res_gs = requests.post(
            f"{BACKEND_URL}/add_gold_standard",
            json={"url": payload.url, "gold_text": payload.gold_text}
        )
        if res_gs.status_code != 200 or res_gs.json().get("status") == "error":
            raise HTTPException(status_code=500, detail="Errore di salvataggio del gold standard")
        
        print(f"DEBUG - Salvataggio completato con successo per URL: {payload.url}")
        return {"status": "success"}
    
    except Exception as e:
        print(f"DEBUG - Errore durante il salvataggio: {e}")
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