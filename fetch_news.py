import os, json, time, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from google import genai

# 구글 뉴스 RSS 기반 언론사별 수집 (차단 회피 및 전 세계 표준화)
MEDIA_SOURCES = {
    "대한민국": {
        "proMedia": "연합뉴스 (주류/공영)", "proDomain": "yna.co.kr", "lang": "ko", "gl": "KR",
        "conMedia": "한겨레 (진보/비판)", "conDomain": "hani.co.kr"
    },
    "미국": {
        "proMedia": "NYT (진보/주류)", "proDomain": "nytimes.com", "lang": "en", "gl": "US",
        "conMedia": "Fox News (보수/반대)", "conDomain": "foxnews.com"
    },
    "일본": {
        "proMedia": "NHK (공영)", "proDomain": "nhk.or.jp", "lang": "ja", "gl": "JP",
        "conMedia": "아사히신문 (진보/비판)", "conDomain": "asahi.com"
    },
    "영국": {
        "proMedia": "BBC (공영)", "proDomain": "bbc.com", "lang": "en", "gl": "GB",
        "conMedia": "The Guardian (진보/비판)", "conDomain": "theguardian.com"
    },
    "중국": {
        "proMedia": "인민망 (관영)", "proDomain": "people.com.cn", "lang": "zh-CN", "gl": "CN",
        "conMedia": "자유아시아방송 (RFA 중문)", "conDomain": "rfa.org/mandarin"
    }
}

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

def get_google_news_rss(domain, lang, gl, limit=10):
    query = urllib.parse.quote(f"site:{domain}")
    url = f"https://google.com{query}&hl={lang}&gl={gl}&ceid={gl}:{lang}"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            xml_data = res.read()
        root = ET.fromstring(xml_data)
        items = []
        for item in root.findall('.//item')[:limit]:
            raw_title = item.find('title').text if item.find('title') is not None else ""
            # 제목 끝에 붙는 ' - 언론사명' 깔끔하게 제거
            title = raw_title.rsplit(' - ', 1)[0].strip()
            link = item.find('link').text if item.find('link') is not None else ""
            if title and link:
                items.append({"orig": title, "url": link.strip()})
        return items
    except Exception as e:
        return [{"orig": f"수집 오류: {str(e)}", "url": "#"}]

def translate_country_news(pro_items, con_items, country):
    if country == "대한민국":
        for it in pro_items + con_items:
            it["ko"] = it["orig"]
        return pro_items, con_items

    all_titles = [it["orig"] for it in pro_items] + [it["orig"] for it in con_items]
    if not all_titles:
        return pro_items, con_items

    prompt = (
        f"다음 {country} 뉴스 헤드라인 {len(all_titles)}개를 자연스러운 한국어 뉴스 제목으로 번역해 "
        f"반드시 동일한 개수의 JSON 문자열 배열로만 반환해줘. 다른 설명은 쓰지 마:\n"
        f"{json.dumps(all_titles, ensure_ascii=False)}"
    )
    try:
        # 한도 방어에 유리한 lite 모델 사용 및 국가당 1회 일괄 요청
        res = client.models.generate_content(model="gemini-2.5-flash-lite", contents=prompt)
        text = res.text.strip().removeprefix("```json").removesuffix("```").strip()
        ko_list = json.loads(text)
        
        p_len = len(pro_items)
        for i, it in enumerate(pro_items):
            it["ko"] = ko_list[i] if i < len(ko_list) else it["orig"]
        for i, it in enumerate(con_items):
            idx = p_len + i
            it["ko"] = ko_list[idx] if idx < len(ko_list) else it["orig"]
    except Exception as e:
        for it in pro_items + con_items:
            it["ko"] = f"[번역대기] {it['orig']}"
    return pro_items, con_items

result = {}
for country, info in MEDIA_SOURCES.items():
    pro_raw = get_google_news_rss(info["proDomain"], info["lang"], info["gl"])
    con_raw = get_google_news_rss(info["conDomain"], info["lang"], info["gl"])
    pro_done, con_done = translate_country_news(pro_raw, con_raw, country)
    result[country] = {
        "proMedia": info["proMedia"],
        "conMedia": info["conMedia"],
        "pro": pro_done,
        "con": con_done
    }
    # 무료 API 분당 속도 제한(RPM) 방어를 위한 휴식
    if country != "대한민국":
        time.sleep(8)

with open("news_data.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
