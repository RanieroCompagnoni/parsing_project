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
        domini_supportati = response.json().get("domains", [])
    except Exception as e:
        print(f"Errore nella richiesta al backend: {e}")
        domini_supportati = []
    
    return templates.TemplateResponse( #passa la lista dei domini supportati al template index.html e renderizza la pagina
        request=request,
        name="index.html",
        context={
            "domains": domini_supportati,
            "parsed_output": None
        }
    )
    
@app.post("/parse", response_class=HTMLResponse)
async def parse(request: Request, url: str = Form(...)): #quando l'utente invia il form con l'url da parsare, fai una richiesta al backend per ottenere il risultato del parsing e poi renderizza la pagina con il risultato
    try:
        response = requests.get(f"{BACKEND_URL}/domains")
        domini_supportati = response.json().get("domains", [])
    except:
        domini_supportati = []
    
    try:
        response = requests.get(f"{BACKEND_URL}/parse", params={"url": url})
        if response.status_code==200:
            parsed_output = response.json()
            error_message = None
        else:
            parsed_output = None
            error_message = response.json().get("detail", "Errore sconosciuto dal backend")
    except Exception as e:
        parsed_output = None
        error_message = str(e)
    
    return templates.TemplateResponse( #ricarica la pagina index.html con il risultato del parsing o con un messaggio di errore
        request=request,
        name="index.html",
        context={
            "domains": domini_supportati,
            "parsed_output": parsed_output,
            "error_message": error_message
        }
    )