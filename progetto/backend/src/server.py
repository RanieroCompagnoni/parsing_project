from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ValidationError, Field
from urllib.parse import urlparse
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
import re, json, os
from typing import List, Optional, Counter, Dict, Tuple
import mistune
from bs4 import BeautifulSoup
import string
import ollama
import mariadb
import difflib
import time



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
    judge_score : float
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
    x_eval: dict = {}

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

class DbStatsOutput(BaseModel):
    web_resources: Dict[str, int]
    gold_standard: Dict[str, int]
    avg_eval: Dict[str, dict]
    avg_eval_judge: Dict[str, float]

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

async def parse_from_html(url : str, html_text : str, title: str | None = None) -> ParserOutput:    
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
        result = await crawler.arun(
            url=f"raw:{html_text}",
            config=crawler_cfg
        )
                
        if not result.success:
            raise HTTPException(status_code=500,detail=f"Errore nel parsing del contenuto locale.")
        
        parsed_text = result.markdown if result.markdown else ""
        parsed_text = re.sub(r'\[\d+\]', '', parsed_text)
        
        return ParserOutput(
            url = url,
            domain = domain,
            title = title,
            html_text = html_text,
            parsed_text = parsed_text
        )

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
                
                result = await parse_from_html(url=url,html_text=html_text, title = db_title)
                return result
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
            SELECT wr.url, wr.domain, wr.title, wr.html_text, gs.gold_text
            FROM web_resources wr
            JOIN gold_standard gs ON wr.url = gs.url
            WHERE wr.url = ?
            """, (url,))
        
        row= cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not row:
            raise HTTPException(status_code=404,detail=f"URL non trovato nel database : {url}")
        
        return GoldStandardOutput(
            url=row[0],
            domain=row[1],
            title=row[2],
            html_text=row[3],
            gold_text=row[4]
        )
        
    except mariadb.Error as e:
        print(f"DEBUG - Errore database in /gold_standard: {e}")
        raise HTTPException(status_code=500,detail=f"Errore di connessione al database.")
    
@app.get("/gold_standard_urls")
def gold_standard_urls(domain : str) -> dict:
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
            SELECT gs.url
            FROM gold_standard gs
            JOIN web_resources wr ON gs.url = wr.url
            WHERE wr.domain = ?
            """, (domain,))
        
        rows= cursor.fetchall()
        cursor.close()
        conn.close()
        
        result = [row[0] for row in rows]
        
        return {"gold_standard_urls": result}
    
    except mariadb.Error as e:
        print(f"DEBUG - Errore database in /gold_standard_urls: {e}")
        raise HTTPException(status_code=500,detail=f"Errore di connessione al database.")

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
            
            cursor.execute("""
                REPLACE INTO evaluations (url, domain, precision_score, recall_score, f1)
                VALUES (?, ?, ?, ?, ?)
            """, (url, domain, eval_result.token_level_eval.precision, eval_result.token_level_eval.recall, eval_result.token_level_eval.f1))
            
            judge_input = EvaluateJudge(parsed_text=parse_result.parsed_text, gold_text=gold_text)
            judge_result = await evaluate_judge(judge_input)            
            
            if judge_result is not None:
                cursor.execute("""
                    REPLACE INTO judge_evaluations (url, domain, judge_score)
                    VALUES (?, ?, ?)
                """, (url, domain, judge_result.judge_score))
                total_judge_score += judge_result.judge_score
                
            conn.commit()
            
            total_precision += eval_result.token_level_eval.precision
            total_recall += eval_result.token_level_eval.recall
            total_f1 += eval_result.token_level_eval.f1
            count += 1
        
        cursor.close()
        conn.close()
        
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

@app.delete("/web_resource")
def delete_web_resource(payload: ResourceDeleteInput) -> AddDeleteOutput:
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

        cursor.execute("DELETE FROM web_resources WHERE url = ?",(payload.url,)) 

        conn.commit()

        cursor.close()
        conn.close()

        return AddDeleteOutput( status="ok" )
    
    except Exception as e:
        print(f"DEBUG - Errore in /delete_web_resource: {e}")
        return AddDeleteOutput(status= "error")

@app.delete("/gold_standard")
def delete_gold_standard(payload: ResourceDeleteInput) -> AddDeleteOutput:
    try:
        conn = mariadb.connect(
            user="my_username",
            password="my_password",
            host="db",
            port=3306,
            database="my_database"
        )

        cursor = conn.cursor()

        cursor.execute("SELECT url FROM gold_standard WHERE url = ?",(payload.url,))
        if cursor.fetchone() is None:
            cursor.close()
            conn.close()
            return AddDeleteOutput(status= "error")

        cursor.execute( "DELETE FROM gold_standard WHERE url = ?",(payload.url,))

        conn.commit()

        cursor.close()
        conn.close()

        return AddDeleteOutput( status="ok")
    except Exception as e:
        print(f"DEBUG - Errore in /delete_gold_standard: {e}")
        return AddDeleteOutput(status= "error")

@app.get("/db_stats")
def get_db_stats() -> DbStatsOutput:
    try:
        conn = mariadb.connect(
            user="my_username",
            password="my_password",
            host="db",
            port=3306,
            database="my_database"
        )

        cursor = conn.cursor()

        web_resources = {}
        gold_standard = {}
        avg_eval = {}
        avg_eval_judge = {}

        cursor.execute("SELECT domain, COUNT(*) FROM web_resources GROUP BY domain")
        for domain, count in cursor.fetchall():
             web_resources[domain] = count

        cursor.execute("""
            SELECT wr.domain, COUNT(*)
            FROM gold_standard gs JOIN web_resources wr ON gs.url = wr.url
            GROUP BY wr.domain
        """)
        for domain, count in cursor.fetchall():
            gold_standard[domain] = count

        cursor.execute("""
            SELECT domain,
                AVG(f1),
                AVG(precision_score),
                AVG(recall_score)
            FROM evaluations
            GROUP BY domain
        """)
        for domain, f1, precision, recall in cursor.fetchall():
            avg_eval[domain] = {
                "token_level_eval": {
                    "f1": f1 or 0.0,
                    "precision": precision or 0.0,
                    "recall": recall or 0.0
                }
            }

        cursor.execute("""
            SELECT domain, AVG(judge_score)
            FROM judge_evaluations
            GROUP BY domain
        """)
        for domain, score in cursor.fetchall():
            avg_eval_judge[domain] = score or 0.0

        cursor.close()
        conn.close()
        return DbStatsOutput(
            web_resources=web_resources,
            gold_standard=gold_standard,
            avg_eval=avg_eval,
            avg_eval_judge=avg_eval_judge
        )
    except:
        raise HTTPException(
            status_code=500,
            detail="Errore nel calcolo delle statistiche"
        )
def remove_markdown(md: str) -> str:
    html = mistune.html(md)
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(True):
        tag.unwrap()
    text = re.sub(r'[ \t]+', ' ', str(soup))
    text = re.sub(r'\n+', '\n', text)
    return text.strip()

""" TAGLIO GOLD E PARSED ALLA STESSA PARTE"""
NUM_CTX = 8192

def _split_netto(parsed: str, gold: str, budget_chars: int) -> List[Tuple[str, str]]:
    tot = len(parsed) + len(gold)
    n = max(2, (tot + budget_chars - 1) // budget_chars)  # ceiling
    out = []
    for i in range(n):
        p = parsed[len(parsed) * i // n : len(parsed) * (i + 1) // n]
        g = gold[len(gold) * i // n : len(gold) * (i + 1) // n]
        if p.strip() or g.strip():
            out.append((p, g))
    return out

def chunka_allineato(parsed: str, gold: str,
                     num_ctx: int = NUM_CTX,
                     soglia_ancora: int = 80) -> List[Tuple[str, str]]:
    print("STO CHUNKANDO")
    budget_chars = int((num_ctx - 1500) * 3.5)

    if len(parsed) + len(gold) <= budget_chars:
        return [(parsed, gold)]

    # --- NUOVO: allineamento a livello di righe ---
    gold_lines = gold.splitlines(keepends=True)
    parsed_lines = parsed.splitlines(keepends=True)

    # SequenceMatcher su liste di righe: molto più veloce
    sm = difflib.SequenceMatcher(a=gold_lines, b=parsed_lines, autojunk=False)
    
    # Riconverti i match da (indice_riga, size_righe) a (offset_char, size_char)
    ancore_char = []
    
    # precalcola offset cumulativi per gold e parsed
    gold_offsets = []
    acc = 0
    for l in gold_lines:
        gold_offsets.append(acc)
        acc += len(l)
    
    parsed_offsets = []
    acc = 0
    for l in parsed_lines:
        parsed_offsets.append(acc)
        acc += len(l)

    for b in sm.get_matching_blocks():
        if b.size == 0:
            continue
        # calcola quanti char coprono queste  righe
        size_chars_gold = sum(len(gold_lines[b.a + k]) for k in range(b.size))
        if size_chars_gold < soglia_ancora:
            continue
        ancore_char.append(difflib.Match(
            a=gold_offsets[b.a],
            b=parsed_offsets[b.b],
            size=size_chars_gold
        ))

    if not ancore_char:
        print("ATTENZIONE: nessuna ancora >= soglia, valuto come chunk unico")
        return _split_netto(parsed, gold, budget_chars)

    # da qui in poi uguale a prima, usa ancore_char invece di ancore
    soglia_target = int(budget_chars * 0.45)

    punti_taglio = []
    for b in ancore_char:
        n = max(1, b.size // soglia_target)
        for k in range(1, n + 1):
            offset = b.size * k // (n + 1)
            offset = _offset_su_newline(gold, b.a, b.size, offset)
            punti_taglio.append((b.a + offset, b.b + offset))
    punti_taglio.sort()

    chunks = []
    inizio_gold = inizio_parsed = 0
    for cut_gold, cut_parsed in punti_taglio:
        if (cut_gold - inizio_gold) >= soglia_target or \
           (cut_parsed - inizio_parsed) >= soglia_target:
            chunks.append((parsed[inizio_parsed:cut_parsed],
                           gold[inizio_gold:cut_gold]))
            inizio_gold, inizio_parsed = cut_gold, cut_parsed

    chunks.append((parsed[inizio_parsed:], gold[inizio_gold:]))
    risultato = [(p, g) for p, g in chunks if p.strip() or g.strip()]
    print(f"DEBUG chunka - chunk finali generati: {len(risultato)}")
    risultato_finale = []
    for p, g in risultato:
        if len(p) + len(g) > budget_chars:
            risultato_finale.extend(_split_netto(p, g, budget_chars))
        else:
            risultato_finale.append((p, g))

    print(f"DEBUG chunka - chunk finali generati: {len(risultato_finale)}")
    return risultato_finale

def _offset_su_newline(testo: str, start: int, size: int, offset: int) -> int:
    fine = start + size
    pos = testo.find('\n', start + offset, fine)
    if pos != -1:
        return pos - start + 1
    return offset

""" TAGLIO GOLD E PARSED ALLA STESSA PARTE"""

def compute_evaluation(parsed_text: str, gold_text: str):
    clean_parsed_text = remove_markdown(parsed_text)
    clean_gold_text = remove_markdown(gold_text)
    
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

    return precision, recall, f1

@app.post("/evaluate")
def evaluate(payload: EvaluationInput) -> EvaluationOutput :
    
    precision, recall, f1 = compute_evaluation(payload.parsed_text, payload.gold_text)

    return EvaluationOutput(
        token_level_eval=TokenLevelEval(
            precision=precision,
            recall=recall,
            f1=f1
        )
    )


def valuta_chunk(parsed_chunk: str, gold_chunk: str,
                 model: str = 'qwen3:4b') -> Optional[Valutazione]:
    output_rules = """
    {
        score : <da 1 a 5 anche in decimi>,
        feedback : <breve descrizione della qualità del parser>
    }
    """
    prompt1 = f""" Devi fare una valutazione su questi 2 testi, analizzando la precisione del mio parser che ha generato in output il parsed_text e confrontarlo con il gold_standard (ovvero il testo atteso).

    <parsed_text>
    {parsed_chunk}
    </parsed_text>

    <gold_standard>
    {gold_chunk}
    </gold_standard>
    """
    system_prompt = f""" Sei un valutatore esperto di parser web. Il tuo compito è confrontare un parsed_text (output del parser) con un gold_standard (testo atteso) e assegnare uno score di qualità.
    Rispondi sempre in italiano e la tua risposta deve avere questa struttura:
    {output_rules}

    IMPORTANTE:
    -Quando pensi di aver trovato una differenza ricontrollala, per evitare qualunque allucinazione in modo da segnalare solo differenze reali.
    -Valuta SOLO il contenuto informativo, NON la formattazione.
    """
    
    ####
    print(f"DEBUG - chunk in input: parsed={len(parsed_chunk)} char, gold={len(gold_chunk)} char")
    t0 = time.perf_counter()
    ####

    response = ollama.chat(
        model=model,
        messages=[{'role': 'system', 'content': system_prompt},
                  {'role': 'user', 'content': prompt1 +  "\n\n/no_think" }],
        format=Valutazione.model_json_schema(),
        think=False, keep_alive=0,
        options={'temperature': 0.7, 'top_p': 0.8, 'top_k': 20,
                 'min_p': 0, 'num_ctx': NUM_CTX, 'presence_penalty': 1.5}
    )
    
    #####
    dt = time.perf_counter() - t0
    print(f"DEBUG - ollama.chat ha impiegato {dt:.1f}s")
    print(f"DEBUG - token input={response.get('prompt_eval_count')} / output={response.get('eval_count')}")
    if response.get('eval_count') and response.get('eval_duration'):
        tps = response['eval_count'] / (response['eval_duration'] / 1e9)
        print(f"DEBUG - {tps:.2f} tok/s")
    # stampa il contenuto grezzo per vedere se c'è del thinking dentro
    print(f"DEBUG - thinking={getattr(response.message, 'thinking', None)!r}")
    print(f"DEBUG - content[:200]={response.message.content[:200]!r}")
    #####
    
    try:
        return Valutazione.model_validate_json(response.message.content)
    except ValidationError as e:
        print("ERRORE NELLA VALIDAZIONE")
        print(f"ERRORE - token input {response['prompt_eval_count']} / output {response['eval_count']}")
        return None


async def compute_evaluate_judge(parsed_text: str, gold_text : str) -> llmOutput:
    model = 'qwen3:4b'

    coppie = chunka_allineato(parsed_text, gold_text,
                              num_ctx=NUM_CTX, soglia_ancora=80)
    print(f"DEBUG - chunk generati: {len(coppie)}")

    somma_pesata = 0.0
    somma_pesi = 0
    feedback_parziali = []
    
    ######
    print(f"DEBUG - chunk generati: {len(coppie)}")
    t_loop = time.perf_counter()
    #####

    for i, (parsed_chunk, gold_chunk) in enumerate(coppie):
        
        
        ####
        t_chunk = time.perf_counter() 
        ####
         
        val = valuta_chunk(parsed_chunk, gold_chunk, model)
        ####
        print(f"DEBUG - chunk {i} totale: {time.perf_counter() - t_chunk:.1f}s")
        ####
        
        if val is None:
            continue
        peso = len(gold_chunk)
        somma_pesata += val.score * peso
        somma_pesi += peso
        feedback_parziali.append(f"[chunk {i}] {val.feedback}")
        print(f"DEBUG - chunk {i}: score={val.score}")
    #####
    print(f"DEBUG - loop completo: {time.perf_counter() - t_loop:.1f}s")
    #####
    if somma_pesi == 0:
        return

    return llmOutput(
        model_name=model,
        judge_score=somma_pesata / somma_pesi,
        judge_feedback=" | ".join(feedback_parziali)
    )
@app.post("/evaluate_judge")
async def evaluate_judge(data : EvaluateJudge) -> llmOutput:
   return await compute_evaluate_judge(parsed_text=data.parsed_text, gold_text=data.gold_text)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
