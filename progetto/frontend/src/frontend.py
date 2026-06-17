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
    
    all_gs_urls = []
    for d in domains:
        try:
            gs_res = requests.get(f"{BACKEND_URL}/gold_standard_urls", params={"domain": d})
            if gs_res.status_code == 200:
                all_gs_urls.extend(gs_res.json().get("gold_standard_urls", []))
        except:
            pass
    
    return templates.TemplateResponse(
        request=request,
        name="tester.html",
        context={
            "domains": domains,
            "parsed_output": None,
            "gs_urls_list": all_gs_urls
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
        
    try:
        dom_response = requests.get(f"{BACKEND_URL}/domains")
        domains = dom_response.json().get("domains", [])
    except:
        domains = []

    all_gs_urls = []
    for d in domains:
        try:
            gs_res = requests.get(f"{BACKEND_URL}/gold_standard_urls", params={"domain": d})
            if gs_res.status_code == 200:
                all_gs_urls.extend(gs_res.json().get("gold_standard_urls", []))
        except:
            pass
    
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
            "gs_urls_list": all_gs_urls
        }
    )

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
        gs_response = requests.get(f"{BACKEND_URL}/gold_standard_urls", params={"domain": domain})
        if gs_response.status_code == 200:
            gs_urls = gs_response.json().get("gold_standard_urls", [])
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

class DeleteInput(BaseModel):
    url: str

@app.delete("/gold-standard/delete")
async def gold_standard_delete(payload: DeleteInput):
    try:
        res_gs = requests.delete(
            f"{BACKEND_URL}/gold_standard",
            json={"url": payload.url}
        )
        res_web = requests.delete(
            f"{BACKEND_URL}/web_resource",
            json={"url": payload.url}
        )
        
        if res_gs.status_code == 200 or res_web.status_code == 200:
            return {"status": "success"}
        else:
            return {"status": "error", "message": "Impossibile eliminare la risorsa dal backend."}
    except Exception as e:
        print(f"DEBUG - Errore durante l'eliminazione: {e}")
        return {"status": "error", "message": str(e)}
    
@app.get("/stats", response_class=HTMLResponse)
async def stats_get(request: Request):
    stats=[]
    global_stats = {
        "total_web": 0,
        "total_gs": 0,
        "avg_f1": 0,
        "total_domains": 0
    }
    try:
        response = requests.get(f"{BACKEND_URL}/db_stats")
        if response.status_code == 200:
            data = response.json()
            
            web_counts = data.get("web_resources", {})
            gs_counts = data.get("gold_standard", {})
            avg_evals = data.get("avg_eval", {})
            avg_judges = data.get("avg_eval_judge", {})
            
            all_domains = set(web_counts.keys()).union(gs_counts.keys())
            
            total_f1_sum = 0.0
            
            for domain in all_domains:
                domain_metrics = avg_evals.get(domain, {}).get("token_level_eval", {})
                f1_avg = domain_metrics.get("f1", 0.0)
                
                avg_judge_raw = avg_judges.get(domain, {})
                domain_stat = {
                    "domain": domain,
                    "count_web": web_counts.get(domain, 0),
                    "count_gs": gs_counts.get(domain, 0),
                    "f1_avg": f1_avg,
                    "precision_avg": domain_metrics.get("precision", 0.0),
                    "recall_avg": domain_metrics.get("recall", 0.0),
                    "score_avg": round(avg_judge_raw.get("judge_score",0.0), 1)
                }
                stats.append(domain_stat)
                
                global_stats["total_web"] += domain_stat["count_web"]
                global_stats["total_gs"] += domain_stat["count_gs"]
                total_f1_sum += f1_avg
            
            global_stats["total_domains"] = len(stats)
            if len(stats) > 0:
                global_stats["avg_f1"] = total_f1_sum / len(stats)
            
    except Exception as e:
        print(f"Errore durante il recupero delle statistiche: {e}")

    return templates.TemplateResponse(
        request=request,
        name="stats.html",
        context={
            "stats": stats,
            "global": global_stats
        }
    )