
import json, asyncio



"""for file in all_file:
    path_dir = f"/home/asteh/parsing_project/progetto/gs_data/{file}"
    
    with open(path_dir, encoding='utf-8') as f:
        data = json.loads(f.read())
        for rec in data:
            print(rec)
""" 
import sys, types
sys.path.insert(0, "/home/asteh/parsing_project/progetto/backend/src")
sys.modules["mariadb"] = types.ModuleType("mariadb")
from server import parse_from_html, compute_evaluate_judge

DIR = "/home/asteh/parsing_project/progetto/gs_data"
all_file = ["en_wikipedia_org_gs.json", "variety_com_gs.json",
            "www_discogs_com_gs.json", "www_uefa_com_gs.json"]

async def main():
    x = 0
    for file in all_file:
        print(file)
        path = f"{DIR}/{file}"
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        for i, rec in enumerate(data):
            print(x, rec['url'])
            x = x +1
            if rec['judge_score'] != 0:          # ripresa dopo interruzione
                continue

            # 1) parsing dell'html (nessun DB)
            parsed = await parse_from_html(
                url=rec["url"],
                html_text=rec["html_text"],
                title=rec.get("title"),
            )
            parsed_text = parsed.parsed_text

            # 2) judge fra parsed e gold
            print("DEBUG : ENTRY JUDGE")
            judge = await compute_evaluate_judge(
                parsed_text=parsed_text,
                gold_text=rec["gold_text"],
            )
            print("DEBUG : EXIT JUDGE")
            if judge is None:                 # puo tornare None
                print(f"{file}[{i}] judge vuoto, salto")
                continue

            # 3) aggiungo SOLO i campi nuovi, il resto del dict resta com'era
            rec["judge_score"]    = judge.judge_score
            rec["judge_feedback"] = judge.judge_feedback
            print(f"{file}[{i}] {rec['url']} -> score={judge.judge_score}")

            # 4) salvo dopo ogni record (judge lento su CPU -> ripartenza sicura)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

asyncio.run(main())