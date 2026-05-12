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
    
@app.get("/gold-standard", response_class=HTMLResponse)
async def gold_standard_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="gold_standard.html",
        context={
            "error_message": "Questa pagina deve ancora essere costruita!"
        }
    )

@app.get("/stats", response_class=HTMLResponse)
async def stats_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="stats.html",
        context={
            "error_message": "Questa pagina deve ancora essere costruita!"
        }
    )