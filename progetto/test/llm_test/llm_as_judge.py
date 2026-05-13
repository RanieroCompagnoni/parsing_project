from ollama import chat
import json
from pydantic import BaseModel, Field, ValidationError
import time
import requests


with open("championsstats.txt", "r", encoding="utf-8") as f:
    gold_standard = f.read()

with open("output.md", "r", encoding="utf-8") as f:
    parsed_text = f.read()

file_output = open('output_modelli.txt', "w")
compare = open('parsed_gold.txt', "w")
#SETTING OTTIMALI PER OGNI MODELLO
settaggi = {
    'ministral-3:3b': {
        'temperature': 0.15,
        'num_ctx' : 32000,
    },
    'qwen3:4b': {
        'temperature': 0.7,
        'top_p': 0.8,
        'top_k': 20,
        'min_p': 0,
        'num_ctx' : 64000,
        'presence_penalty': 1.5,
    },
    'llama3.2:3b': {
        'temperature': 0.6,
        'top_p': 0.9,
        'num_ctx' : 32000,
    },
    'phi4-mini': {
        'temperature': 0.3,
        'num_ctx' : 32000,
    },
    'gemma4:e2b': {
        'temperature': 1.0,
        'top_p': 0.95,
        'top_k': 64,
        'min_p': 0.0,
        'num_ctx' : 32000,
    },
}


#####       /PROMPT

#STRUTTURA RISPOSTA 
class Valutazione(BaseModel):
    score : float = Field(ge=1, le=5, description="Punteggio da 1 a 5, anche in decimi")
    feedback : str = Field(description="breve descrizione della qualità del parser")

#AI
def ollama_chat(modello, parsed_text, gold_standard):
    
    output_rules = """
    {
        score : <da 1 a 5 anche in decimi>,
        feedback : <breve descrizione della qualità del parser>
    }
    """
    prompt1 = f""" Devi fare una valutazione su questi 2 testi, analizzando la precisione del mio parser che ha generato in output il parsed_text e confrontarlo con il gold_standard (ovvero il testo atteso).

    <parsed_text>
    {parsed_text}
    </parsed_text>

    <gold_standard>
    {gold_standard}
    </gold_standard>
    """

    system_prompt = f""" Sei un valutatore esperto di parser web. Il tuo compito è confrontare un parsed_text (output del parser) con un gold_standard (testo atteso) e assegnare uno score di qualità.
    Rispondi sempre in italiano e la tua risposta deve avere questa struttura:
    {output_rules}

    IMPORTANTE:
    -Quando pensi di aver trovato una differenza ricontrollala, per evitare qualunque allucinazione in modo da segnalare solo differenze reali.
    -Valuta SOLO il contenuto informativo, NON la formattazione.
    """
    
    file_output.write("SYSTEM PROMPT :" + system_prompt + "\n")
    file_output.write("PROMPT : " + prompt1 + "\n")
    
    response = chat(
        model= modello,
        messages=[{'role' : 'system', 'content' : system_prompt},{'role': 'user', 'content': prompt1 }],
        format=Valutazione.model_json_schema(),
        think=False,
        keep_alive=0,
        options=settaggi[modello]
    )
    
    
    
    ##OUTPUT 
    
    
    
    try:
        print(f"DEBUG - lunghezza risposta: {len(response.message.content)}")
        file_output.write(f"DEBUG - risposta grezza: {response.message.content[:500]}")
        
        output = Valutazione.model_validate_json(response.message.content)
        
    except ValidationError as e:
        file_output.write(f"ERRORE NELLA VALIDAZIONE \n")
        print("ERRORE NELLA  VALIDAZIONE")
        
        file_output.write(f"ERRORE - Token in input: {response['prompt_eval_count']} \n")
        file_output.write(f"ERRORE - Token in output: {response['eval_count']} \n ")
        file_output.write(f"ERRORE - Totale: {response['prompt_eval_count'] + response['eval_count']} \n")
        
        print(f"DEBUG - token in input : {response['prompt_eval_count']}  -- token in output {response['eval_count']} -- totale {response['prompt_eval_count'] + response['eval_count']}")
        return 
    
    file_output.write(f"SCORE :   {output.score} \n")
    file_output.write(f"FEEDBACK :    {output.feedback} \n")
    
    #DATI TOKEN 
    

    file_output.write(f"Token in input: {response['prompt_eval_count']} \n")
    file_output.write(f"Token in output: {response['eval_count']} \n ")
    file_output.write(f"Totale: {response['prompt_eval_count'] + response['eval_count']} \n")
    

def server_test():
    #CHIEDO I DOMINI
    url = "http://localhost:8003/domains"
    response = requests.get(url)


    '''
    with open("response.json", "w") as f:
        json.dump(response.json(), f, indent=2, ensure_ascii=False)
    '''
    domain = response.json()
    
    for dominio in domain['domains']:
        #CHIEDO GS PER DOMINIO
        url = f"http://localhost:8003/full_gold_standard"
        print(url)
        response = requests.get(url, params={'domain' : {dominio}})
        data = response.json()
        for gold in data['gold_standard']:
            print(gold['url'])
            
            ##RICHIESTA PARSED_TEXT
            url = "http://localhost:8003/parse"
            params = {
                    'url' : gold['url'],
                    'html_text' : gold['html_text'],
            }
            res_parser = requests.post(url, json=params)
            parsed_response = res_parser.json()
            ##print(f"URL : {gold['url']}  + PARSED_TEXT : {parsed_response['parsed_text']}  GOLD STANDARD : {gold['gold_text']}")
            
            
            modello = 'qwen3:4b'
            
            #STATS
            file_output.write(f"ORA STO UTILIZZANDO IL MODELLO :  {modello} \n")
            print(f"ORA STO UTILIZZANDO IL MODELLO :  {modello}")
            
            inizio = time.perf_counter()
            compare.write(f"PARSED TEXT -->  {parsed_response['parsed_text']}")
            compare.write(f"GOLD TEXT -->  {gold['gold_text']} \n")
            #ollama_chat(modello , parsed_response['parsed_text'], gold['gold_text'])
            
            fine = time.perf_counter()
            
            durata = fine - inizio
            
            #time.sleep(5)
            
            file_output.write(f"TEMPO IMPIEGATO DA {modello} : {durata:.2f} \n")
            print(f"TEMPO IMPIEGATO DA {modello} : {durata:.2f}")
            
            
        
    




#print(response.message.content)
'''output = json.loads(response.message.content)
print(f"SCORE :   {output['score']}")
print(f"FEEDBACK :    {output['feedback']}")
'''

def endpoint_test():
    #RICHIESTA DOMINI SUPPORTATI
    url = "http://localhost:8003/domains"
    response = requests.get(url)
    domain = response.json()
    
    for dominio in domain['domains']:
        #RICHIESTA GOLD STANDARD DOMINIO
        url = f"http://localhost:8003/full_gold_standard"
        print(url)
        response = requests.get(url, params={'domain' : {dominio}})
        data = response.json()
        for gold in data['gold_standard']:
            print("sono in gold standard")
            url = "http://localhost:8003/parse"
            params = {
                    'url' : gold['url'],
                    'html_text' : gold['html_text'],
            }
            
            res_parser = requests.post(url, json=params)
            parsed_response = res_parser.json()
            
            print("sono in evaluate")
            url =  "http://localhost:8003/evaluate_judge"
            params = {
                'parsed_text' : parsed_response['parsed_text'],
                'gold_text' : gold['gold_text'],
            }
            
            res_llm = requests.post(url, json=params)
            parsed_llm_res = res_llm.json()
            print("risposta evaluate")
            print(parsed_llm_res)
            
            

if __name__ == '__main__':
    
    #modelli = ['ministral-3:3b', 'gemma4:e2b', 'qwen3:4b', 'llama3.2:3b', 'phi4-mini']
    modelli = ['qwen3:4b']
    #server_test()
    endpoint_test()
    
    '''
    file_output.write("SYSTEM PROMPT :" + system_prompt + "\n")
    file_output.write("PROMPT : " + prompt1 + "\n")
    
    for modello in modelli:
        file_output.write(f"ORA STO UTILIZZANDO IL MODELLO :  {modello} \n")
        print(f"ORA STO UTILIZZANDO IL MODELLO :  {modello}")
        
        inizio = time.perf_counter()
        
        ollama_chat(modello)
        
        fine = time.perf_counter()
        
        durata = fine - inizio
        
        file_output.write(f"TEMPO IMPIEGATO DA {modello} : {durata:.2f} \n")
        print(f"TEMPO IMPIEGATO DA {modello} : {durata:.2f}")
    
    '''