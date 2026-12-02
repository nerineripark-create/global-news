import os, json, urllib.request, xml.etree.ElementTree as ET
from google import genai

# 테스트용 주요 5개국 언론사 RSS 목록 (추후 55개국으로 확장)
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
        "proMedia": "BBC (공영)", "proRss": "http://bbci.co.uk",
        "conMedia": "The Guardian (진보/비판)", "conRss": "https://theguardian.com"
    },
    "중국": {
        "proMedia": "인민망 (관영)", "proRss": "http://people.com.cn",
        "conMedia": "자유아시아방송 (RFA 중문)", "conRss": "https://rfa.org"
    }
}

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

def get_rss_items(url, limit=10):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            xml_data = res.read()
        root = ET.fromstring(xml_data)
        items = []
        for item in root.findall('.//item')[:limit]:
            title = item.find('title').text if item.find('title') is not None else ""
            link = item.find('link').text if item.find('link') is not None else ""
            if title and link:
                items.append({"orig": title.strip(), "url": link.strip()})
        return items
    except Exception as e:
        return [{"orig": f"수집 오류: {str(e)}", "url": "#"}]

def translate_batch(items, country):
    if country == "대한민국":
        for it in items:
            it["ko"] = it["orig"]
        return items
    titles = [it["orig"] for it in items]
    prompt = f"다음 {country} 뉴스 헤드라인 {len(titles)}개를 자연스러운 한국어 뉴스 제목으로 번역해 JSON 배열(문자열 리스트)로만 반환해줘. 다른 설명은 쓰지 마:\n{json.dumps(titles, ensure_ascii=False)}"
    try:
        res = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        text = res.text.strip().removeprefix("```json").removesuffix("```").strip()
        ko_list = json.loads(text)
        for i, it in enumerate(items):
            it["ko"] = ko_list[i] if i < len(ko_list) else it["orig"]
    except:
        for it in items:
            it["ko"] = it["orig"]
    return items

result = {}
for country, info in MEDIA_SOURCES.items():
    pro_raw = get_rss_items(info["proRss"])
    con_raw = get_rss_items(info["conRss"])
    result[country] = {
        "proMedia": info["proMedia"],
        "conMedia": info["conMedia"],
        "pro": translate_batch(pro_raw, country),
        "con": translate_batch(con_raw, country)
    }

with open("news_data.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
