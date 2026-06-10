import json


with open("/home/asteh/parsing_project/progetto/gs_data/www_discogs_com_gs.json", "r", encoding='utf-8') as f:
    dati = json.load(f)
with open("gold.txt", "r", encoding='utf-8') as f:
    gold = f.read()
for entry in dati:
    print(entry['url'])
    if(entry['url'] == "https://www.discogs.com/it/artist/1357693-Bruno-Mars"):
        entry['gold_text'] = gold
    
with open("/home/asteh/parsing_project/progetto/gs_data/www_discogs_com_gs.json", "w", encoding='utf-8') as f:
    json.dump(dati, f, ensure_ascii=False, indent=2)