

import requests
import json

url = "http://127.0.0.1:8000/fullgs_eval"

response = requests.get(url)



with open("response.json", "w") as f:
    json.dump(response.json(), f, indent=2, ensure_ascii=False)
    

aa = response.json()

print(aa["html_text"])

