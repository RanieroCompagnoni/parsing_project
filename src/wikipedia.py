import asyncio, re
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
from collections import Counter

def token_level_eval(output: str) -> None:
    extracted_token = output.lower().split()

    with open("en.wikipedia.org_wiki_Minerva.txt", "r", encoding="utf-8") as gs:
        gs_text = gs.read()
        gs_token = gs_text.lower().split()

    #dizionari con [token : conteggio_apparizioni_token]
    extracted_counter = Counter(extracted_token)
    gs_counter = Counter(gs_token)

    #prendi solo token comuni e con il minimo di conteggio 
    intersection = extracted_counter & gs_counter

    #sommo tutti i conteggi dell'intersezione (token corretti)
    correct = sum(intersection.values())

    precision = correct / sum(extracted_counter.values()) 

    recall = correct / sum(gs_counter.values())

    F1 = 2 * precision * recall / (precision + recall)

    print(f"Precisione: {precision:.4f}")
    print(f"Recall: {recall:.4f}")
    print(f"F1: {F1:.4f}")

async def main():

    md_generator = DefaultMarkdownGenerator(
        options={
            "ignore_links" : True
        }
    )

    browser_cfg = BrowserConfig(headless=False)
    crawler_cfg = CrawlerRunConfig(cache_mode=CacheMode.BYPASS, 
                                   css_selector="div.mw-body-content",
                                   target_elements=["p,h2,h3"],
                                   excluded_selector="h2#See_also, h2#References, h2#External_links, h3#Bibliography",
                                   markdown_generator=md_generator)
    """
    manca la gestione delle liste <ul><li> (si perde un po' di info) ma 
    aggiungendo <ul> si prende anche molta altra roba che è difficile da rimuovere
    anche le table mancano per lo stesso motivo 
    il codice va bene a meno di pagine wiki con molte info in tabelle e liste
    in quel caso si ottiene recall bassa
    """
    async with AsyncWebCrawler(config=browser_cfg) as crawler:

        result = await crawler.arun(
            url = "https://en.wikipedia.org/wiki/Minerva",
            config = crawler_cfg
        )

        output = result.markdown

        #toglie simboli ## titoli
        output = re.sub(r'^#+\s+', '', output, flags=re.MULTILINE)
        #toglie simboli ** ** parole in grassetto
        output = re.sub(r'\*\*(.*?)\*\*', r'\1', output)
        #toglie simboli _ _ parole in corsivo
        output = re.sub(r'_(.*?)_', r'\1', output)
        #toglie [numero] , se usavo excluded sup nel crawler toglieva anche testo informativo
        output = re.sub(r'\[\d+\]', '', output)

        with open ("output.md", "w", encoding="utf-8") as file:
            file.write(output)
        
        token_level_eval(output)

asyncio.run(main())