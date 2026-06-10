import asyncio, re
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
from collections import Counter
import json

def token_level_eval(output: str, url : str) -> None:
    dic_url_text = {
        "https://en.wikipedia.org/wiki/BabelNet" : "en.wikipedia.org_wiki_BabelNet.txt",
        "https://en.wikipedia.org/wiki/Minerva" : "en.wikipedia.org_wiki_Minerva.txt",
        "https://en.wikipedia.org/wiki/Python_(programming_language)" : "en.wikipedia.org_wiki_Python.txt" ,
        "https://it.uefa.com/news-media/news/02a3-2028ff46d684-cdc3f3b9220c-1000--aperta-la-vendita-dei-biglietti-per-le-finali-delle-compe/" : "it.uefa.com⁄news-media⁄news⁄02a3-2028ff46d684-cdc3f3b9220c-1000--aperta-la-vendita-dei-biglietti-per-le-finali-delle-compe.txt",
        "https://www.uefa.com/uefachampionsleague/news/0252-0e98c715bb79-dea77f56e2bd-1000--champions-league-final-records-and-statistics/" : "www.uefa.com⁄uefachampionsleague⁄news⁄0252-0e98c715bb79-dea77f56e2bd-1000--champions-league-final-records-and-statistics.txt",
        "https://it.uefa.com/womenseuro/news/029b-1e4ccc02eb28-6b03e7021e1c-1000--inghilterra-italia-2-1-dts-doppio-colpo-in-extremis-inghil/" : "it.uefa.com⁄womenseuro⁄news⁄029b-1e4ccc02eb28-6b03e7021e1c-1000--inghilterra-italia-2-1-dts-doppio-colpo-in-extremis-inghil.txt",
        "https://variety.com/2025/music/news/go-gos-roxy-reunion-clem-burke-coachella-concert-review-1236366492/" : "variety.com⁄2025⁄music⁄news⁄go-gos-roxy-reunion-clem-burke-coachella-concert-review-1236366492.txt",
        "https://variety.com/2026/film/news/john-lithgow-jk-rowling-views-misrepresented-dumbledore-1236706217/#article-comments" : "variety.com⁄2026⁄film⁄news⁄john-lithgow-jk-rowling-views-misrepresented-dumbledore-1236706217⁄#article-comments.txt",
        "https://www.discogs.com/artist/67435-Vanilla-Ice" : "discogs.com⁄artist⁄67435-Vanilla-Ice.txt",
        "https://www.discogs.com/release/37101258-John-Frusciante-To-Record-Only-Water-For-Ten-Days" : "discogs.com⁄release⁄37101258-John-Frusciante-To-Record-Only-Water-For-Ten-Days.txt",
        "https://en.wikipedia.org/wiki/Sapienza_University_of_Rome" : "sapienza_gol_standard_wikipedia.txt",
        "https://www.discogs.com/artist/45467-Pink-Floyd" : "pink_floid.txt",
        "https://www.discogs.com/release/37101258-John-Frusciante-To-Record-Only-Water-For-Ten-Days" : "john_frusciante.txt",
        "https://www.discogs.com/it/artist/1357693-Bruno-Mars" : "bruno_mars.txt"
    
    }
    
    
    extracted_token = output.lower().split()
    filename = dic_url_text[url]
    with open(filename, "r", encoding="utf-8") as gs:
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

async def eval(url : str) ->str:
    #INSERISCI URL DA PARSARE
    url_crawl = url

    #PRENDE LE LISTE SOLO SE NON E' WIKIPEDIA
    if "en.wikipedia.org" in url_crawl.strip('/'):
        target_e = ["p,h1,h2,h3, th, td, li"]
    elif "variety.com" in url_crawl.strip('/'):
        target_e = ["article"]
    elif "discogs" in url_crawl.strip("/"):
        target_e = ["tr, h1,  li"]
    else:
        target_e = ["p,h1,h2,h3,li"]
    
    md_generator = DefaultMarkdownGenerator(
        options={
            "ignore_links" : True
        }
    )
    ex_select = 'div#esi-footer-root, div[id^="__header_root_"] , div.nav-wrapper,  div.mw-references-columns,div.side-box, h2#Further_reading, h3#Sources,ul.noprint,ol.references, table.nomobile, div.mw-footer-container, div.catlinks, div.mw-references-wrap, div.vector-dropdown-content,  ul.vector-toc-contents, div.vector-header-container, div.vector-pinned-container, div.vector-page-toolbar-container, span.mw-editsection, table.infobox ,div.navbox, td.mobileStacked_Zbgf9, div.side__gnpk, td.actionstd_XVLXb, img, button, h2#See_also, h2#References, h2#External_links, h3#Bibliography, h2.vector-pinnable-header-label, h2.hidden, h3.navbar-competitions-title, div.footer-wrap-neutral, div.new_article_container ,section.author-details, aside.lrv-a-space-children-vertical, div.main-menu, div.header-main, div.one-trust-group-container, div.injected-related-story , div.pmc-contextual-player, div.article-tags, div.promo-article-end, div.story-grid, div.ob-widget, section.newswire__wrapper, div.article-meta, span.lrv-a-screen-reader-only, figure.o-figure, div.author-social__share, div#article-comments, div#comments-loaded, div#comments-loading, noscript, div.o-comments-link, form#commentform, div#comments, div.author-toggle'
    nuovo_test = " table.releases_mxLkA,div.mw-references-columns,div.side-box, h2#Further_reading, h3#Sources,ul.noprint,ol.references, table.nomobile, div.mw-footer-container, div.catlinks, div.mw-references-wrap, div.vector-dropdown-content,  ul.vector-toc-contents, div.vector-header-container, div.vector-pinned-container, div.vector-page-toolbar-container, span.mw-editsection, table.infobox ,div.navbox, td.mobileStacked_Zbgf9, div.side__gnpk, td.actionstd_XVLXb, img, header, button, h2#See_also, h2#References, h2#External_links, h3#Bibliography, h2.vector-pinnable-header-label, h2.hidden, h3.navbar-competitions-title, div.footer-wrap-neutral, div.new_article_container ,section.author-details, aside.lrv-a-space-children-vertical, div.main-menu, div.header-main, div.one-trust-group-container, div.injected-related-story , div.pmc-contextual-player, div.article-tags, div.promo-article-end, div.story-grid, div.ob-widget, section.newswire__wrapper, div.article-meta, span.lrv-a-screen-reader-only, figure.o-figure, div.author-social__share, div#article-comments, div#comments-loaded, div#comments-loading, noscript, div.o-comments-link, form#commentform, div#comments, div.author-toggle"
    
    browser_cfg = BrowserConfig(headless=False)
    crawler_cfg = CrawlerRunConfig(cache_mode=CacheMode.BYPASS,
                                   target_elements=target_e,
                                   excluded_selector=ex_select,
                                   markdown_generator=md_generator,
                                   )
    """
    manca la gestione delle liste <ul><li> (si perde un po' di info) ma 
    aggiungendo <ul> si prende anche molta altra roba che è difficile da rimuovere
    anche le table mancano per lo stesso motivo 
    il codice va bene a meno di pagine wiki con molte info in tabelle e liste
    in quel caso si ottiene recall bassa
    """
    
    async with AsyncWebCrawler(config=browser_cfg) as crawler:
        
        result = await crawler.arun(
            url = url_crawl,
            config = crawler_cfg
        )
        html_text = result.html
        with open("codicesorgente.txt", "w", encoding="utf-8") as out:
            out.write(html_text)
        output = result.markdown
        print(output)
        
        with open("output.md", "w", encoding='utf-8') as f:
            f.write(output)
        
        """
        output = result.markdown
        output_token_eval = result.markdown
        
       

        #toglie simboli ## titoli
        output_token_eval = re.sub(r'^#+\s+', '', output_token_eval, flags=re.MULTILINE)
        #toglie simboli ** ** parole in grassetto
        output_token_eval = re.sub(r'\*\*(.*?)\*\*', r'\1', output_token_eval)
        #toglie simboli _ _ parole in corsivo
        output_token_eval = re.sub(r'_(.*?)_', r'\1', output_token_eval)
        #toglie [numero] , se usavo excluded sup nel crawler toglieva anche testo informativo
        output_token_eval = re.sub(r'\[\d+\]', '', output_token_eval)
        #pulizia ** non matchati
        output_token_eval = re.sub(r'\*\*', '', output_token_eval)
        output_token_eval = re.sub(r'\|', '', output_token_eval)
        
        
        #pulisce il markdown finale
        output = re.sub(r'\*\*(.*?)\*\*', r'\1', output)
        #toglie simboli _ _ parole in corsivo
        output = re.sub(r'_(.*?)_', r'\1', output)
        #pulizia ** non matchati
        output = re.sub(r'\*\*', '', output)
        output = re.sub(r'\|', '', output)
        
        
        output = re.sub(r'\[\d+\]', '', output)
        
        
        with open ("output.md", "w", encoding="utf-8") as file:
            file.write(output)
        
        token_level_eval(output_token_eval, url_crawl)
        print("EVAL CON TESTO MARKDOWN")
        token_level_eval(output, url_crawl)
        """
        print(output)
        return html_text


async def main():
    with open("/home/asteh/parsing_project/progetto/gs_data/www_discogs_com_gs.json", "r", encoding="utf-8") as f:
        dati = json.load(f)   # dati è una lista di dizionari
    
    for entry in dati:
        print(entry['url'])
        nuovo_html = await eval(entry['url'])
        entry['html_text'] = nuovo_html
    
    with open("/home/asteh/parsing_project/progetto/gs_data/www_discogs_com_gs.json", "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=2)
    
asyncio.run(eval("https://www.discogs.com/it/artist/1124645-Taylor-Swift"))
