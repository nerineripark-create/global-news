import os, json, time, requests, xml.etree.ElementTree as ET
from google import genai

MEDIA_SOURCES = {
    "대한민국": {
        "proMedia": "연합뉴스 (주류/공영)", "proRss": "https://yna.co.kr",
        "conMedia": "한겨레 (진보/비판)", "conRss": "https://hani.co.kr"
    },
    "미국": {
        "proMedia": "NYT (진보/주류)", "proRss": "https://nytimes.com",
        "conMedia": "Fox News (보수/반대)", "conRss": "https://foxnews.com"
    },
    "일본": {
        "proMedia": "NHK (공영)", "proRss": "https://nhk.or.jp",
        "conMedia": "아사히신문 (진보/비판)", "conRss": "https://asahi.com"
    },
    "영국": {
        "proMedia": "BBC (공영)", "proRss": "https://bbci.co.uk",
        "conMedia": "The Guardian (진보/비판)", "conRss": "https://theguardian.com"
    },
    "중국": {
        "proMedia": "신화망 (관영)", "proRss": "http://xinhuanet.com",
        "conMedia": "RFA 자유아시아방송", "conRss": "https://rfa.org"
    }
}

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

def get_rss(url, limit=10):
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        res = requests.get(url, headers=headers, timeout=15)
        root = ET.fromstring(res.content)
        items = []
        # 일반 RSS(item)와 RDF 형식 모두 지원
        nodes = root.findall('.//item') or root.findall('.//{http://purl.org}item')
        for item in nodes[:limit]:
            t = item.find('title') if item.find('title') is not None else item.find('{http://purl.org}title')
            l = item.find('link') if item.find('link') is not None else item.find('{http://purl.org}link')
            if t is not None and t.text and l is not None and l.text:
                items.append({"orig": t.text.strip(), "url": l.text.strip()})
        return items if items else [{"orig": "기사 없음", "url": "#"}]
    except Exception as e:
        return [{"orig": f"오류: {str(e)}", "url": "#"}]

def translate_all(pro, con, country):
    if country == "대한민국":
        for x in pro + con: x["ko"] = x["orig"]
        return pro, con
    titles = [x["orig"] for x in pro + con]
    prompt = f"{country} 뉴스 제목 {len(titles)}개를 자연스러운 한국어 헤드라인으로 번역해 JSON 배열로만 답해줘:\n{json.dumps(titles, ensure_ascii=False)}"
    try:
        res = client.models.generate_content(model="gemini-2.5-flash-lite", contents=prompt)
        txt = res.text.strip().removeprefix("```json").removesuffix("```").strip()
        ko = json.loads(txt)
        for i, x in enumerate(pro): x["ko"] = ko[i] if i < len(ko) else x["orig"]
        for i, x in enumerate(con): x["ko"] = ko[len(pro)+i] if len(pro)+i < len(ko) else x["orig"]
    except:
        for x in pro + con: x["ko"] = f"[번역대기] {x['orig']}"
    return pro, con

result = {}
for c, info in MEDIA_SOURCES.items():
    p, cn = translate_all(get_rss(info["proRss"]), get_rss(info["conRss"]), c)
    result[c] = {"proMedia": info["proMedia"], "conMedia": info["conMedia"], "pro": p, "con": cn}
    if c != "대한민국": time.sleep(10)

with open("news_data.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
