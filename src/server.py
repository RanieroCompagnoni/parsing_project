from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from urllib.parse import urlparse
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator



app = FastAPI(title="Parser")

class ParserOutput(BaseModel):
    url : str
    domain : str
    title : str
    html_text : str
    parsed_text : str

SUPPORTED_DOMAINS = {"en.wikipedia.org"}

def get_parser_config(domain : str):
    parsers = {
        "en.wikipedia.org" : {
            "css_selector" : "div.mw-body-content",
            "target_elements" : ["p,h2,h3"],
            "excluded_selecto" : "h2#See_also, h2#References, h2#External_links, h3#Bibliography"
        }
    }
    return parsers.get(domain)

@app.get("/parsed_output")
def parse(url : str) -> ParserOutput:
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


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)