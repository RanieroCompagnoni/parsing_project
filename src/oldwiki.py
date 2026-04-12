import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from bs4 import BeautifulSoup


from collections import Counter

def evaluation(output: str) -> None:
    extracted_token = output.lower().split()

    with open("en.wikipedia.org_wiki_Minerva.txt", "r", encoding="utf-8") as gs:
        gs_text = gs.read()
        gs_token = gs_text.lower().split()

    #dizionari con [token : conteggio_token]
    extracted_counter = Counter(extracted_token)
    gs_counter = Counter(gs_token)

    #prendi solo token comuni e con il minimo di conteggio 
    intersection = extracted_counter & gs_counter

    #sommo tutti i conteggi dell'intersezione ( token corretti)
    correct = sum(intersection.values())

    precision = correct / sum(extracted_counter.values()) 

    recall = correct / sum(gs_counter.values())

    F1 = 2 * precision * recall / (precision + recall)

    print(f"Precisione: {precision:.4f}")
    print(f"Recall: {recall:.4f}")
    print(f"F1: {F1:.4f}")

async def main():
    
  
    browser_conf = BrowserConfig(headless=True)  # or False to see the browser
    run_conf = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        css_selector="div.mw-body-content",
        prettiify=True
    )

    async with AsyncWebCrawler(config=browser_conf) as crawler:
        result = await crawler.arun(
            url="https://en.wikipedia.org/wiki/Minerva",
            config=run_conf
        )
        
        print(result.url)
    with open("output.md", "w", encoding="utf-8") as f:
            soup = BeautifulSoup(result.html, "html.parser")

            toc = soup.find("div", {"class": "vector-toc-text"})
            if toc:
                toc.decompose()
                
            tables = soup.find_all("table")
            for table in tables:
                table.decompose()

            figures = soup.find_all("figure")
            for figure in figures:
                figure.decompose()

            notes = soup.find_all("div",{"class": "hatnote navigation-not-searchable"})
            for note in notes:
                note.decompose()

            short_description =  soup.find("div",{"class": "shortdescription nomobile noexcerpt noprint searchaux"})
            if short_description:
                short_description.decompose()

            edit_sections = soup.find_all("span",{"class": "mw-editsection"})
            for edit_section in edit_sections:
                edit_section.decompose()

            print_footer =  soup.find("div",{"class": "printfooter"})
            if print_footer:
                print_footer.decompose()

            for a in soup.find_all("a"):
                a.replace_with(a.get_text())

            for sup in soup.find_all("sup"):
                sup.decompose()

            unwanted_sections = [
                "References",         
                "Bibliography",        
                "External_links",       
                "See_also"              
            ]
            """
            scorre sezioni da eliminare e ne trova il titolo
            poi risale nel parent (struttura wiki : 
            <parent>
                <div class=heading>
                    <h2>...</h2>
                </div>
                <sibiling>
                    ...
                </sibiling>
            </parent>
            )
            elimina il titolo e itera sui vicini ,
            se il vicino è un titolo si ferma e passa alla sezione successiva
            altrimenti lo elimina 
            """
            for section in unwanted_sections:
                heading = soup.find(["h2","h3"],{"id":section})
                if heading:
                    parent = heading.parent
                    heading.decompose()
                    if parent:
                        for sibiling in parent.find_next_siblings():
                            if sibiling.find(["h2","h3"]):
                                break
                            else:
                                sibiling.decompose()
            
            output = str(soup.get_text())
            f.write(output)
            evaluation(output)

if __name__ == "__main__":
    asyncio.run(main())

    


