from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import requests

app=FastAPI(title="Frontend")
templates=Jinja2Templates(directory="templates") #cartella templates nella stessa directory di frontend.py. Li ci saranno i file html

BACKEND_URL = "http://backend:8000" #url del backend sulla rete docker

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    
    try: #prova a fare una richiesta al backend per ottenere i domini supportati
        response = requests.get(f"{BACKEND_URL}/domains")
        domains = response.json().get("domains", [])
    except Exception as e:
        print(f"Errore nella richiesta al backend: {e}")
        domains = []
    
    lista_url_gs = []
    for domain in domains:
        try:
            response_gs = requests.get(f"{BACKEND_URL}/full_gold_standard", params={"domain": domain})
            if response_gs.status_code == 200:
                for item in response_gs.json().get("gold_standard", []):
                    lista_url_gs.append(item["url"])
        except:
            pass #se c'è un errore nella richiesta per il gold standard di un dominio, semplicemente ignora quel dominio e continua con gli altri
    
    return templates.TemplateResponse( #passa la lista dei domini supportati al template index.html e renderizza la pagina
        request=request,
        name="index.html",
        context={
            "domains": domains,
            "gs_urls": lista_url_gs,
            "parsed_output": None
        }
    )
    
@app.post("/parse", response_class=HTMLResponse)
async def parse(request: Request, url: str = Form(...)): #quando l'utente invia il form con l'url da parsare, fai una richiesta al backend per ottenere il risultato del parsing e poi renderizza la pagina con il risultato
    try:
        response = requests.get(f"{BACKEND_URL}/domains")
        domains = response.json().get("domains", [])
    except:
        domains = []
    
    lista_url_gs = []
    for domain in domains:
        try:
            response_gs = requests.get(f"{BACKEND_URL}/full_gold_standard", params={"domain": domain})
            if response_gs.status_code == 200:
                for item in response_gs.json().get("gold_standard", []):
                    lista_url_gs.append(item["url"])
        except:
            pass
    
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
                eval_response = requests.post(f"{BACKEND_URL}/evaluate", params={
                    "parsed_text": parsed_output["parsed_text"],
                    "gold_text": gs_data["gold_text"]
                })
                if eval_response.status_code==200:
                    metrics = eval_response.json().get("token_level_eval")
        else:
            error_message = response.json().get("detail", "Errore sconosciuto dal backend")
    except Exception as e:
        error_message = str(e)
    
    return templates.TemplateResponse( #ricarica la pagina index.html con il risultato del parsing o con un messaggio di errore
        request=request,
        name="index.html",
        context={
            "domains": domains,
            "gs_urls": lista_url_gs,
            "parsed_output": parsed_output,
            "gs_data": gs_data,
            "metrics": metrics,
            "error_message": error_message
        }
    )