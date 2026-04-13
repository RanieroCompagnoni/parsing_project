from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from urllib.parse import urlparse
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
import re
from typing import List, Optional

app = FastAPI(title="Parser")

class ParserOutput(BaseModel):
    url : str
    domain : str
    title : Optional[str] = None
    html_text : str
    parsed_text : str

class ParserConfig(BaseModel):
    target_elements : List[str]
    excluded_selector : str


SUPPORTED_DOMAINS = {"en.wikipedia.org"}

def get_parser_config(domain : str) -> ParserConfig:
    parsers = {
        "en.wikipedia.org" :  ParserConfig(
            target_elements = ["p,h2,h3"],
            excluded_selector = "h2#See_also, h2#References, h2#External_links, h3#Bibliography, h2.vector-pinnable-header-label"
        )
    }

    return parsers.get(domain,ParserConfig(
                        target_elements = ["p"],
                        excluded_selector = ""
                    ))

@app.get("/parse")
async def parse(url : str) -> ParserOutput:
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
            url = url,
            config = crawler_cfg
        )

        if not result:
            raise HTTPException(status_code=404,detail=f"URL Irraggiungibile")
    
        parsed_text = result.markdown
        parsed_text = re.sub(r'^#+\s+', '', parsed_text, flags=re.MULTILINE)
        parsed_text = re.sub(r'\*\*(.*?)\*\*', r'\1', parsed_text)
        parsed_text = re.sub(r'_(.*?)_', r'\1', parsed_text)
        parsed_text = re.sub(r'\[\d+\]', '', parsed_text)

        return ParserOutput(
            url = url,
            domain = domain,
            title = result.metadata.get("title"),
            html_text = result.html,
            parsed_text = parsed_text
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
