

import requests
import json

url = "http://127.0.0.1:8000/parse"
body = {
    'url' : "https://www.discogs.com/it/artist/1357693-Bruno-Mars"
}

response = requests.get(url, params=body)

with open('/home/asteh/parsing_project/progetto/test/bruno_mars.txt', 'r', encoding='utf-8') as f:
    gold_text = f.read()



with open("response.json", "w") as f:
    data = response.json()
    res = {
        'url' : data["url"],
        'domain' : data["domain"],
        'title' : data["title"],
        'html_text' : data["html_text"],
        'gold_text' : gold_text
    }
    json.dump(res, f, indent=2, ensure_ascii=False)
    



