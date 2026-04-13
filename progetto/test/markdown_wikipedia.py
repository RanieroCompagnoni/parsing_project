import asyncio, os, re, csv
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator

async def main():
    
    md_generator = DefaultMarkdownGenerator(
        options={
            "ignore_links" : True
        }
    )

    browser_cfg = BrowserConfig(headless=False)
    crawler_cfg = CrawlerRunConfig(cache_mode=CacheMode.BYPASS,
                                   target_elements=["p","h1","h2","h3","li"],
                                   markdown_generator=md_generator
                                   )

    async with AsyncWebCrawler(config=browser_cfg) as crawler:

        result = await crawler.arun(
            url = "https://en.wikipedia.org/wiki/Minerva",
            config = crawler_cfg
        )

        clean_markdown = result.markdown

        # **testo** -> testo  (parole in grassetto)
        clean_markdown = re.sub(r'\*\*(.*?)\*\*', r'\1', clean_markdown)

        # _testo_ o *testo* -> testo   (parole in corsivo)
        clean_markdown = re.sub(r'[_*](.*?)[_*]', r'\1', clean_markdown)

        # rimuove i # ma mantiene il testo dei titoli  
        clean_markdown = re.sub(r'^#{1,3}\s+', '', clean_markdown, flags=re.MULTILINE)

        script_dir = os.path.dirname(os.path.abspath(__file__))
        source_dir = os.path.dirname(script_dir)

        data_dir = os.path.join(source_dir, "data")

        file_path = os.path.join(data_dir, "parsed_text.txt")
        with open ("output.md", "w", encoding="utf-8") as file:
            file.write(clean_markdown)

        
        url = result.url
        title = result.metadata.get("title")
        domain = "wikipedia.org"
        html_text = result.html
        parsed_text = clean_markdown

        """
        file_path = os.path.join(data_dir, "output.csv")
        file_exists = os.path.isfile(file_path)
        
        with open (file_path, "w", encoding="utf-8") as file:
            if not file_exists:
                file.write("url,domain,title,html_text,parsed_text\n")
            writer = csv.writer(file)
            writer.writerow([url, domain, title, html_text, parsed_text])
        """
        

asyncio.run(main())