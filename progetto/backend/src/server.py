from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ValidationError, Field
from urllib.parse import urlparse
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
import re, json, os
from typing import List, Optional, Counter, Dict
import mistune
from bs4 import BeautifulSoup
import string
import ollama
import mariadb

app = FastAPI(title="Parser")

class ParserOutput(BaseModel):
    url : str
    domain : str
    title : Optional[str] = None
    html_text : str
    parsed_text : str

class Valutazione(BaseModel):
    score : float = Field(ge=1, le=5, description="Punteggio da 1 a 5, anche in decimi")
    feedback : str = Field(description="breve descrizione della qualità del parser")

class llmOutput(BaseModel):
    model_name : str
    judge_score : int
    judge_feedback : str
    
class EvaluateJudge(BaseModel):
    gold_text : str
    parsed_text : str

class ParserConfig(BaseModel):
    target_elements : List[str]
    excluded_selector : str

class TokenLevelEval(BaseModel):
    precision: float
    recall: float
    f1: float

class EvaluationOutput(BaseModel):
    token_level_eval: TokenLevelEval

class Domains(BaseModel):
    domains : List[str]

class GoldStandardOutput(BaseModel):
    url : str
    domain : str
    title : Optional[str] = None
    html_text : str
    gold_text : str
    
class ParseInput(BaseModel):
    url: str
    local: bool = False
    
class EvaluationInput(BaseModel):
    parsed_text: str
    gold_text: str
    
class FullEvaluationOutput(BaseModel):
    token_level_eval: TokenLevelEval
    judge_score: float
    x_eval: dict = {}

class StatusOutput(BaseModel):
    backend: str
    database: str
    ollama: str

class DatabaseSchemaOutput(BaseModel):
    web_resources: Dict[str, str]
    gold_standard: Dict[str, str]

class AddDeleteOutput(BaseModel):
    status : str
    
class WebResourceInput(BaseModel):
    url : str
    html_text : str
    
class GoldStandardInput(BaseModel):
    url : str
    gold_text : str
    
class ResourceDeleteInput(BaseModel):
    url : str

def get_supported_domains():
    server_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(server_dir)
    project_dir = backend_dir
    file_path = os.path.join(project_dir, "domains.json")
    print(file_path)
    with open(file_path,"r") as f:
        data = json.load(f)
        return set(data.get("domains",[]))
    
SUPPORTED_DOMAINS = get_supported_domains()

def get_parser_config(domain : str) -> ParserConfig:
    ex_selector = " table.releases_mxLkA,div.mw-references-columns,div.side-box, h2#Further_reading, h3#Sources,ul.noprint,ol.references, table.nomobile, div.mw-footer-container, div.catlinks, div.mw-references-wrap, div.vector-dropdown-content,  ul.vector-toc-contents, div.vector-header-container, div.vector-pinned-container, div.vector-page-toolbar-container, span.mw-editsection, table.infobox ,div.navbox, td.mobileStacked_Zbgf9, div.side__gnpk, td.actionstd_XVLXb, img, header, button, h2#See_also, h2#References, h2#External_links, h3#Bibliography, h2.vector-pinnable-header-label, h2.hidden, h3.navbar-competitions-title, div.footer-wrap-neutral, div.new_article_container ,section.author-details, aside.lrv-a-space-children-vertical, div.main-menu, div.header-main, div.one-trust-group-container, div.injected-related-story , div.pmc-contextual-player, div.article-tags, div.promo-article-end, div.story-grid, div.ob-widget, section.newswire__wrapper, div.article-meta, span.lrv-a-screen-reader-only, figure.o-figure, div.author-social__share, div#article-comments, div#comments-loaded, div#comments-loading, noscript, div.o-comments-link, form#commentform, div#comments, div.author-toggle"
    ex_selector_discogs = "table.releases_mxLkA,div.mw-references-columns,div.side-box, h2#Further_reading, h3#Sources,ul.noprint,ol.references, table.nomobile, div.mw-footer-container, div.catlinks, div.mw-references-wrap, div.vector-dropdown-content,  ul.vector-toc-contents, div.vector-header-container, div.vector-pinned-container, div.vector-page-toolbar-container, span.mw-editsection, table.infobox ,div.navbox, td.mobileStacked_Zbgf9, div.side__gnpk, td.actionstd_XVLXb, img, button, h2#See_also, h2#References, h2#External_links, h3#Bibliography, h2.vector-pinnable-header-label, h2.hidden, h3.navbar-competitions-title, div.footer-wrap-neutral, div.new_article_container ,section.author-details, aside.lrv-a-space-children-vertical, div.main-menu, div.header-main, div.one-trust-group-container, div.injected-related-story , div.pmc-contextual-player, div.article-tags, div.promo-article-end, div.story-grid, div.ob-widget, section.newswire__wrapper, div.article-meta, span.lrv-a-screen-reader-only, figure.o-figure, div.author-social__share, div#article-comments, div#comments-loaded, div#comments-loading, noscript, div.o-comments-link, form#commentform, div#comments, div.author-toggle"
    parsers = {
        "en.wikipedia.org" :  ParserConfig(
            target_elements = ["p,h1,h2,h3, th, td"],
            excluded_selector = ex_selector
        ),
        "www.uefa.com" : ParserConfig(
            target_elements=["p,h1,h2,h3,li"],
            excluded_selector= ex_selector
        ),
        "www.discogs.com" : ParserConfig(
            target_elements= ["tr, h1, li"],
            excluded_selector=  ex_selector_discogs
        ),
        "variety.com" : ParserConfig(
            target_elements= ["article"],
            excluded_selector = ex_selector
        )
    }

    return parsers.get(domain,ParserConfig(
                        target_elements = ["p"],
                        excluded_selector = ""
                    ))

@app.get("/status", response_model=StatusOutput)
def get_status():
    status_report = {
        "backend": "ok",
        "database": "error",
        "ollama": "error"
    }
    try:
        conn=mariadb.connect(
            user="my_username",
            password="my_password",
            host="db",
            port=3306,
            database="my_database",
            connect_timeout=2
        )
        conn.ping()
        conn.close()
        status_report["database"] = "ok"
    except Exception as e:
        print(f"DEBUG - Errore connessione database: {e}")
        status_report["database"] = "error"
        
    try:
        ollama.list()
        status_report["ollama"] = "ok"
    except Exception as e:
        print(f"DEBUG - Errore connessione Ollama: {e}")
        status_report["ollama"] = "error"
        
    return StatusOutput(**status_report)

@app.get("/db_schema")
def get_db_schema() -> DatabaseSchemaOutput:
    try:
        conn=mariadb.connect(
            user="my_username",
            password="my_password",
            host="db",
            port=3306,
            database="my_database",
            connect_timeout=2
        )
        cursor = conn.cursor()

        schema = {
            "web_resources": {},
            "gold_standard": {}
        }

        cursor.execute("""
            SELECT 
                COLUMN_NAME,
                COLUMN_TYPE,
                COLUMN_KEY
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = 'my_database' 
                AND TABLE_NAME = 'web_resources'
            ORDER BY ORDINAL_POSITION
        """)
        
        for col in cursor.fetchall():
            column_name = col[0]
            column_type = col[1] 
            column_key = col[2]

            if column_key == 'PRI':
                column_type += ", PK"
            
            schema["web_resources"][column_name] = column_type
        
        cursor.execute("""
            SELECT 
                COLUMN_NAME,
                COLUMN_TYPE,
                COLUMN_KEY
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = 'my_database' 
                AND TABLE_NAME = 'gold_standard'
            ORDER BY ORDINAL_POSITION
        """)
        
        for col in cursor.fetchall():
            column_name = col[0]
            column_type = col[1]
            column_key = col[2]
            
            if column_key == 'PRI':
                column_type += ", PK"
            
            if column_name == 'url':
                column_type += ", FK(web_resources.url)"
            
            schema["gold_standard"][column_name] = column_type
        
        cursor.close()
        conn.close()
        
        return DatabaseSchemaOutput(
            web_resources=schema["web_resources"],
            gold_standard=schema["gold_standard"]
        )
            
    except Exception as e:
        print(f"DEBUG - Errore in /db_schema: {e}")
        raise HTTPException(status_code=500, detail="Errore di connessione al database.")

@app.post("/parse")
async def parse_url_endpoint(payload: ParseInput) -> ParserOutput:
    url = payload.url
    local = payload.local
    
    parsed_url = urlparse(url)
    domain = parsed_url.netloc

    if domain not in SUPPORTED_DOMAINS:
        raise HTTPException(status_code=400,detail=f"Dominio non supportato : {domain}")
    
    config = get_parser_config(domain)

    md_generator = DefaultMarkdownGenerator(
        options={
            "ignore_links" : True
        }
    )

    browser_cfg = BrowserConfig(headless=True)
    crawler_cfg = CrawlerRunConfig(cache_mode=CacheMode.BYPASS,
                                target_elements=config.target_elements,
                                excluded_selector = config.excluded_selector,
                                markdown_generator=md_generator)

    async with AsyncWebCrawler(config=browser_cfg) as crawler:
        if local:
            try:
                conn = mariadb.connect(
                    user="my_username", password="my_password",
                    host="db", port=3306, database="my_database"
                )
                cursor= conn.cursor()
                cursor.execute("SELECT html_text, title FROM web_resources WHERE url = ?",(url,))
                row = cursor.fetchone()
                cursor.close()
                conn.close()
                
                if not row:
                    raise HTTPException(status_code=404,detail=f"URL non trovato in locale. Salvalo prima dal Gold Standard.")
                
                html_text = row[0]
                db_title = row[1]
                
                result = await crawler.arun(
                    url = f"raw:{html_text}",
                    config = crawler_cfg
                )
                
                if not result.success:
                    raise HTTPException(status_code=500,detail=f"Errore nel parsing del contenuto locale.")
                
                parsed_text = result.markdown if result.markdown else ""
                parsed_text = re.sub(r'\[\d+\]', '', parsed_text)
                
                return ParserOutput(
                    url = url,
                    domain = domain,
                    title = db_title,
                    html_text = html_text,
                    parsed_text = parsed_text
                )
            except mariadb.Error as e:
                print(f"DEBUG - Errore database in /parse locale: {e}")
                raise HTTPException(status_code=500,detail=f"Errore di connessione al database.")
            
        else:
            result = await crawler.arun(
                url = url,
                config = crawler_cfg
            )

            if not result.success or result.status_code == 404:
                raise HTTPException(status_code=404,detail=f"URL Irraggiungibile")
    
            parsed_text = result.markdown if result.markdown else ""
            #pulizia numeri
            parsed_text = re.sub(r'\[\d+\]', '', parsed_text)

            return ParserOutput(
                url = url,
                domain = domain,
                title = result.metadata.get("title"),
                html_text = result.html,
                parsed_text = parsed_text
            )

@app.get("/domains")
def get_domains()->Domains:
    return Domains(
        domains = list(SUPPORTED_DOMAINS)
    )

@app.get("/gold_standard")
def gold_standard(url : str) -> GoldStandardOutput:
    parsed_url = urlparse(url)
    domain = parsed_url.netloc

    if domain not in SUPPORTED_DOMAINS:
        raise HTTPException(status_code=404,detail=f"Dominio non supportato : {domain}")
    
    filename = domain.replace('.', '_') + '_gs.json'
    server_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(server_dir)
    project_dir = backend_dir

    gs_data_dir = os.path.join(project_dir, "gs_data")
    filepath  = os.path.join(gs_data_dir, filename)

    if not os.path.exists(filepath):
        raise HTTPException(status_code=404,detail="Gold Standard non trovato")
    with open(filepath, 'r', encoding='utf-8') as f:
        gs_entries = json.load(f)
        correct_entry = None
        for entry in gs_entries:
            if entry['url'] == url:
                correct_entry = entry
                break
        if correct_entry is None:
            raise HTTPException(status_code=404,detail=f"Url Non Presente : {url}")
        
        return GoldStandardOutput(
            url=correct_entry['url'],
            domain=correct_entry['domain'],
            title=correct_entry['title'],
            html_text=correct_entry['html_text'],
            gold_text=correct_entry['gold_text']
        )
    
@app.get("/full_gold_standard")
def full_gold_standard(domain : str) -> dict:
    if domain not in SUPPORTED_DOMAINS:
        raise HTTPException(status_code=404,detail=f"Dominio non supportato : {domain}")
    
    filename = domain.replace('.', '_') + '_gs.json'
    server_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(server_dir)
    project_dir = backend_dir

    gs_data_dir = os.path.join(project_dir, "gs_data")
    filepath  = os.path.join(gs_data_dir, filename)
    print(filepath)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404,detail="Gold Standard non trovato")
    with open(filepath, 'r', encoding='utf-8') as f:
        gs_entries = json.load(f)
        result = []
        for entry in gs_entries:
            result.append(GoldStandardOutput(
                url=entry['url'],
                domain=entry['domain'],
                title=entry.get('title'),
                html_text=entry['html_text'],
                gold_text=entry['gold_text']
            ))
        return {"gold_standard": result}

@app.get("/full_gs_eval", response_model=FullEvaluationOutput)
async def full_gs_eval(domain : str):
    if domain not in SUPPORTED_DOMAINS:
        raise HTTPException(status_code=404,detail=f"Dominio non supportato : {domain}")
    
    try:
        conn = mariadb.connect(
            user="my_username",
            password="my_password",
            host="db",
            port=3306,
            database="my_database"
        )
        cursor = conn.cursor()
        cursor.execute("""
            SELECT gs.url, gs.gold_text
            FROM gold_standard gs
            JOIN web_resources wr ON gs.url = wr.url
            WHERE wr.domain = ?
        """, (domain,))
        
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        if not rows:
            raise HTTPException(status_code=404, detail="Nessun Gold Standard trovato per questo dominio.")
        
        total_precision = 0.0
        total_recall = 0.0
        total_f1 = 0.0
        total_judge_score = 0.0
        count = 0
        
        for row in rows:
            url = row[0]
            gold_text = row[1]

            parse_input= ParseInput(url=url, local=True)
            parse_result = await parse_url_endpoint(parse_input)
            
            eval_input = EvaluationInput(parsed_text=parse_result.parsed_text, gold_text=gold_text)
            eval_result = evaluate(eval_input)

            total_precision += eval_result.token_level_eval.precision
            total_recall += eval_result.token_level_eval.recall
            total_f1 += eval_result.token_level_eval.f1
            
            judge_input = EvaluateJudge(parsed_text=parse_result.parsed_text, gold_text=gold_text)
            judge_result = await evaluate_judge(judge_input)
            
            if judge_result is not None:
                total_judge_score += judge_result.judge_score
            
            count += 1
        
        avg_precision = total_precision / count if count > 0 else 0.0
        avg_recall = total_recall / count if count > 0 else 0.0
        avg_f1 = total_f1 / count if count > 0 else 0.0
        avg_judge_score = total_judge_score / count if count > 0 else 0.0
        
        return FullEvaluationOutput(
            token_level_eval=TokenLevelEval(
                precision=avg_precision,
                recall=avg_recall,
                f1=avg_f1
            ),
            judge_score=avg_judge_score,
            x_eval={}
        )
        
    except mariadb.Error as e:
        print(f"DEBUG - Errore database in /full_gs_eval: {e}")
        raise HTTPException(status_code=500, detail="Errore di connessione al database.")
    
@app.post("/add_web_resource")
def add_web_resource(payload: WebResourceInput) -> AddDeleteOutput:
    try:
        conn = mariadb.connect(
            user="my_username",
            password="my_password",
            host="db",
            port=3306,
            database="my_database"
        )

        cursor = conn.cursor()

        parsed_url = urlparse(payload.url)
        domain = parsed_url.netloc
        soup = BeautifulSoup(payload.html_text, "html.parser")
        title = soup.title.string if soup.title else ""
        cursor.execute("INSERT IGNORE INTO web_resources(url, domain, title, html_text, created_at) VALUES (?, ?, ?, ?, NOW())", (payload.url,domain,title,payload.html_text))

        conn.commit()

        cursor.close()
        conn.close()

        return AddDeleteOutput(status = "ok")
    except Exception as e:
        print(f"DEBUG - Errore in /add_web_resource: {e}")
        return AddDeleteOutput(status= "error")
    
@app.post("/add_gold_standard")
def add_gold_standard(payload: GoldStandardInput) -> AddDeleteOutput:
    try:
        conn = mariadb.connect(
            user="my_username",
            password="my_password",
            host="db",
            port=3306,
            database="my_database"
        )

        cursor = conn.cursor()

        cursor.execute("SELECT url FROM web_resources where url = ?",(payload.url,))        
        if cursor.fetchone() is None:
            cursor.close()
            conn.close()
            return AddDeleteOutput(status= "error")

        cursor.execute("REPLACE INTO gold_standard(url, gold_text, created_at) VALUES (?, ?, NOW())", (payload.url,payload.gold_text))

        conn.commit()

        cursor.close()
        conn.close()

        return AddDeleteOutput(status = "ok")
    except Exception as e:
        print(f"DEBUG - Errore in /add_gold_standard: {e}")
        return AddDeleteOutput(status= "error")

def remove_markdown(md: str) -> str:
    html = mistune.html(md)
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(True):
        tag.unwrap()
    text = re.sub(r'[ \t]+', ' ', str(soup))
    text = re.sub(r'\n+', '\n', text)
    return text.strip()
  
@app.post("/evaluate")
def evaluate(payload: EvaluationInput) -> EvaluationOutput :
    
    clean_parsed_text = remove_markdown(payload.parsed_text)
    clean_gold_text = remove_markdown(payload.gold_text)
    
    clean_parsed_text = clean_parsed_text.translate(str.maketrans('', '', string.punctuation))
    clean_gold_text = clean_gold_text.translate(str.maketrans('', '', string.punctuation))
    
    extracted_token = clean_parsed_text.lower().split()
    gs_token = clean_gold_text.lower().split()

    #dizionari con [token : conteggio_apparizioni_token]
    extracted_counter = Counter(extracted_token)
    gs_counter = Counter(gs_token)

    #prendi solo token comuni e con il minimo di conteggio 
    intersection = extracted_counter & gs_counter

    #sommo tutti i conteggi dell'intersezione (token corretti)
    correct = sum(intersection.values())
    total_extracted = sum(extracted_counter.values())
    total_gs = sum(gs_counter.values())
    
    precision = (correct /total_extracted) if total_extracted > 0 else 0.0
    recall = (correct / total_gs) if total_gs > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    return EvaluationOutput(
        token_level_eval=TokenLevelEval(
            precision=precision,
            recall=recall,
            f1=f1
        )
    )

@app.post("/evaluate_judge")
async def evaluate_judge(data : EvaluateJudge) -> llmOutput:
    model = 'qwen3:4b'
    parsed_text = data.parsed_text
    gold_text = data.gold_text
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
    {gold_text}
    </gold_standard>
    """

    system_prompt = f""" Sei un valutatore esperto di parser web. Il tuo compito è confrontare un parsed_text (output del parser) con un gold_standard (testo atteso) e assegnare uno score di qualità.
    Rispondi sempre in italiano e la tua risposta deve avere questa struttura:
    {output_rules}

    IMPORTANTE:
    -Quando pensi di aver trovato una differenza ricontrollala, per evitare qualunque allucinazione in modo da segnalare solo differenze reali.
    -Valuta SOLO il contenuto informativo, NON la formattazione.
    """
    
    #print("SYSTEM PROMPT :" + system_prompt)
    #print("PROMPT : " + prompt1)
    
    response = ollama.chat(
        model= model,
        messages=[{'role' : 'system', 'content' : system_prompt},{'role': 'user', 'content': prompt1 }],
        format=Valutazione.model_json_schema(),
        think=False,
        keep_alive=0,
        options={
        'temperature': 0.7,
        'top_p': 0.8,
        'top_k': 20,
        'min_p': 0,
        'num_ctx' : 64000,
        'presence_penalty': 1.5,
        }
    )

    ##OUTPUT 
    try:
        print(f"DEBUG - lunghezza risposta: {len(response.message.content)}")
        #print(f"DEBUG - risposta grezza: {response.message.content[:500]}")
        
        output = Valutazione.model_validate_json(response.message.content)
        
    except ValidationError as e:
        print("ERRORE NELLA  VALIDAZIONE")
        
        print(f"ERRORE - Token in input: {response['prompt_eval_count']} ")
        print(f"ERRORE - Token in output: {response['eval_count']}  ")
        print(f"ERRORE - Totale: {response['prompt_eval_count'] + response['eval_count']} ")
        
        print(f"DEBUG - token in input : {response['prompt_eval_count']}  -- token in output {response['eval_count']} -- totale {response['prompt_eval_count'] + response['eval_count']}")
        return 
    
    print(f"SCORE :   {output.score} ")
    print(f"FEEDBACK :    {output.feedback} ")
    
    #DATI TOKEN 
    print(f"Token in input: {response['prompt_eval_count']} ")
    print(f"Token in output: {response['eval_count']}  ")
    print(f"Totale: {response['prompt_eval_count'] + response['eval_count']} ")
    
    return llmOutput(
        model_name=model,
        judge_score=output.score,
        judge_feedback=output.feedback
    )
    
    """
    print(f"SCORE :   {output.score} ")
    print(f"FEEDBACK :    {output.feedback} ")
    
    #DATI TOKEN 
    print(f"Token in input: {response['prompt_eval_count']} ")
    print(f"Token in output: {response['eval_count']}  ")
    print(f"Totale: {response['prompt_eval_count'] + response['eval_count']} ")
    """
    
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
