import asyncio
import json
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.extraction_strategy import JsonCssExtractionStrategy

async def main():
    schema = {
        "name": "Wikipedia Articles",
        "baseSelector": "main#content",
        "fields": [
            {
                "name": "title",
                "selector": "h1",
                "type": "text"
            },
            {
                "name": "content",
                "type": "nested_list",
                "selector": "div.mw-parser-output > p, div.mw-parser-output > h2, div.mw-parser-output > h3",
                "fields": [
                    {
                        "name": "text",
                        "type": "text"
                    },
                    {
                        "name": "tag",
                        "type": "attribute",
                        "attribute": "nodeName"
                    }
                ]
            }
        ]
    }
    
    extraction_strategy = JsonCssExtractionStrategy(schema, verbose=True)
    browser_cfg = BrowserConfig(headless=False)
    crawler_cfg = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        extraction_strategy=extraction_strategy,
        
    )

    async with AsyncWebCrawler(config=browser_cfg) as crawler:
        result = await crawler.arun(
            url="https://en.wikipedia.org/wiki/Minerva",
            config=crawler_cfg
        )

    print(result.extracted_content)

asyncio.run(main())