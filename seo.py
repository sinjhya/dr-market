"""검색·AI 답변 엔진용 정적 페이지 만들기.
자바스크립트를 실행하지 않는 수집 로봇도 읽을 수 있게
- 첫 화면(index.html)에 오늘 요약을 HTML로 미리 넣고
- 품목마다 /price/<id>/ 정적 페이지를 만들고
- sitemap.xml, robots.txt, llms.txt를 만든다.
"""
import os, json, html, datetime as dt

UNIT = {'spinach': ('한 근', 3.75, '375g'), 'lettuce': ('한 근', 3.75, '375g'), 'pepper': ('한 봉', 2, '200g'),
        'potato': ('1kg', 10, ''), 'oyster': ('한 팩', 2, '200g'), 'king': ('한 팩', 4, '400g'), 'enoki': ('한 봉', 1, '150g'),
        'cucumber': ('1개', .1, ''), 'apple': ('1개', .1, ''), 'tangerine': ('3kg', 3 / 0.9, '', '10개'), 'leek': ('한 단', 1, '1kg'),
        'strawberry': ('한 팩', 1, '500g')}
W = {'apple': 2.3, 'tangerine': 1.8, 'strawberry': 1.5, 'cabbage': 1.3, 'tomato': 1.3, 'garlic': 1.3, 'sweetpotato': 1.0, 'leek': .9,
     'onion': .7, 'lettuce': .6, 'radish': .6, 'potato': .6, 'cucumber': .6, 'pepper': .6, 'paprika': .6, 'zucchini': .5,
     'spinach': .3, 'jjokpa': .3, 'oyster': .3, 'enoki': .3, 'king': .3}
SEA = [('봄', (3, 4, 5)), ('여름', (6, 7, 8)), ('가을', (9, 10, 11)), ('겨울', (12, 1, 2))]
E = html.escape


def won(n): return f'{round(n):,}원'
def r10(n): return round(n / 10) * 10
def ga(w):
    c = ord(w[-1]); return '이' if 0xAC00 <= c <= 0xD7A3 and (c - 0xAC00) % 28 else '가'
def eun(w):
    c = ord(w[-1]); return '은' if 0xAC00 <= c <= 0xD7A3 and (c - 0xAC00) % 28 else '는'


def convert(items):
    keys = ['bokjori', 'gyeongdong', 'mart', 'martLo', 'martHi']
    for i in items:
        u = UNIT.get(i['id'])
        if not u or (len(u) > 3 and i.get('unit') != u[3]): continue
        f = u[1]
        for o in [i.get('cur'), i.get('prv')] + list(i.get('weeks') or []):
            if not o: continue
            for k in keys:
                if isinstance(o.get(k), (int, float)): o[k] = round(o[k] * f / 10) * 10
        i['unit'] = u[0] + (f'({u[2]})' if u[2] else '')
    return items


def facts(i, Y):
    c, p = i['cur'], i.get('prv') or {}
    b, m = c.get('bokjori'), c.get('mart')
    out = {'b': b, 'm': m, 'g': c.get('gyeongdong')}
    out['chg'] = (b / p['bokjori'] - 1) * 100 if b and p.get('bokjori') else None
    out['vs'] = (b / m - 1) * 100 if b and m else None
    ws = [w for w in i.get('weeks', []) if w.get('bokjori') and w.get('mart')][-4:]
    rec = None
    if len(ws) == 4:
        g = [(w['bokjori'] / w['mart'] - 1) * 100 for w in ws]
        t, mm = sum(x <= -5 for x in g), sum(x >= 5 for x in g)
        rec = ('최근 한 달 내내 시장이 더 쌌어요' if t == 4 else '최근 한 달은 시장이 더 싼 편이에요' if t == 3 else
               '최근 한 달 내내 마트가 더 쌌어요' if mm == 4 else '최근 한 달은 마트가 더 싼 편이에요' if mm == 3 else
               '최근 한 달은 시장과 마트가 비슷했어요' if t + mm == 0 else '최근 한 달은 주마다 싼 곳이 바뀌었어요')
    out['recent'] = rec
    y = Y.get(i['id'])
    seas = []
    if y and y.get('g'):
        for n, ms in SEA:
            xs = sorted(x for d, x in y['g'] if int(d[:2]) in ms)
            if len(xs) < 4: seas.append((n, None, None)); continue
            med = xs[len(xs) // 2]
            seas.append((n, '시장' if med <= -5 else '마트' if med >= 5 else '비슷', med))
    out['seasons'] = seas
    return out


def verdict(name, f):
    if f['vs'] is None:
        return f"{name} 시장 가격은 아직 조사 중이에요"
    d = r10(abs(f['m'] - f['b']))
    if f['vs'] <= -5: return f"이번 주는 전통시장이 {d:,}원 싸요"
    if f['vs'] >= 5: return f"이번 주는 대형마트가 {d:,}원 싸요"
    return "이번 주는 전통시장과 대형마트가 비슷해요"


def season_line(name, seas):
    T = [n for n, r, _ in seas if r == '시장']; M = [n for n, r, _ in seas if r == '마트']
    if not seas or all(r is None for _, r, _ in seas): return ''
    if len(T) == 4: return f'{name}{eun(name)} 사계절 내내 시장이 싸요'
    if len(M) == 4: return f'{name}{eun(name)} 사계절 내내 마트가 싸요'
    parts = []
    if T: parts.append(f"{'·'.join(T)}엔 시장")
    if M: parts.append(f"{'·'.join(M)}엔 마트")
    return f"{name}{eun(name)} {', '.join(parts)}가 싸요" if parts else f'{name}{eun(name)} 계절과 상관없이 시장과 마트가 비슷해요'


STYLE = '''<style>body{margin:0;font-family:Pretendard,-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;color:#191f28;background:#fff;word-break:keep-all}
.w{max-width:480px;margin:0 auto;padding:20px}a{color:#2f6fed}h1{font-size:26px;line-height:1.35;margin:8px 0}h2{font-size:18px;margin:32px 0 8px}
p,li,td,th,dd{font-size:15px;line-height:1.7;color:#4e5968}table{width:100%;border-collapse:collapse}td,th{padding:8px 0;border-bottom:1px solid #e8ebf0;text-align:left}
td.r{text-align:right;color:#191f28;font-weight:600}.cta{display:block;text-align:center;margin:28px 0;padding:14px;border-radius:12px;background:#2f6fed;color:#fff;font-weight:700;text-decoration:none}
dt{font-weight:700;margin-top:14px}dd{margin:4px 0 0}small{color:#8b95a1}</style>'''


def build_static(here, site, data, year, news, cfg):
    items = convert(json.loads(json.dumps(data['items'])))
    end = data['end']; d = dt.date(int(end[:4]), int(end[4:6]), int(end[6:]))
    day = f'{d.month}월 {d.day}일'
    live = [i for i in items if i.get('cur')]
    F = {i['id']: facts(i, year) for i in live}
    ga_snip = cfg.get('_analytics', '')

    # 품목 페이지
    for i in live:
        f = F[i['id']]; n = i['name']; u = i['unit']
        title = f"{n} 가격 {day} · 길동복조리시장 vs 대형마트 | 시장박사"
        v = verdict(n, f)
        desc = f"{n} {u} 기준 {day} 조사: 길동복조리시장 {won(f['b']) if f['b'] else '조사 없음'}, 서울 대형마트 {won(f['m']) if f['m'] else '조사 없음'}. {v}."
        rows = [('길동복조리시장', f['b']), ('경동시장', f['g']), ('서울 대형마트(가운데 값)', f['m'])]
        qa = [(f"{n}, 전통시장이 싸요 마트가 싸요?", f"{day} 조사 기준 {u}에 길동복조리시장 {won(f['b']) if f['b'] else '조사 없음'}, 서울 대형마트 {won(f['m']) if f['m'] else '조사 없음'}이에요. {v}." + (f" {f['recent']}." if f['recent'] else ''))]
        if f['chg'] is not None:
            qa.append((f"{n} 값이 지난주보다 올랐어요?", f"길동복조리시장 {n} 값은 지난주보다 {abs(round(f['chg']))}% {'내렸어요' if f['chg'] < 0 else '올랐어요'}." if round(f['chg']) else f"길동복조리시장 {n} 값은 지난주와 같아요."))
        sl = season_line(n, f['seasons'])
        if sl: qa.append((f"{n}는 언제 시장에서 사는 게 좋아요?", f"지난 1년 주별 가격을 계절별로 보면 {sl}. 1년치 기록이라 해마다 달라질 수 있어요."))
        faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
        url = f"{cfg['site']}/price/{i['id']}/"
        body = f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:image" content="{cfg['site']}/og.png"><meta property="og:url" content="{url}">
<script type="application/ld+json">{json.dumps(faq, ensure_ascii=False)}</script>{ga_snip}{STYLE}</head><body><main class="w">
<p><a href="{cfg['site']}/">시장박사</a> · 강동구 전통시장 장보기 정보</p>
<h1>{E(n)} 가격: {E(v)}</h1><p>{E(u)} 기준 · {day} 조사 · 최근 5개 조사일 가운데 값</p>
<table><tr><th>어디서</th><th style="text-align:right">가격</th></tr>{''.join(f'<tr><td>{E(a)}</td><td class="r">{won(b) if b else "—"}</td></tr>' for a, b in rows)}
<tr><td>둔촌역전통시장 · 암사종합시장</td><td class="r"><small>12월 21일부터 현장 조사</small></td></tr></table>
{f"<p>{E(f['recent'])}</p>" if f['recent'] else ''}{f"<p>{E(sl)}</p>" if sl else ''}
<h2>자주 묻는 질문</h2><dl>{''.join(f'<dt>{E(q)}</dt><dd>{E(a)}</dd>' for q, a in qa)}</dl>
<a class="cta" href="{cfg['site']}/?ch=seo#item/{i['id']}">시장박사에서 오늘 가격 보기</a>
<h2>다른 품목</h2><p>{' · '.join(f'<a href="{cfg["site"]}/price/{j["id"]}/">{E(j["name"])}</a>' for j in live if j['id'] != i['id'])}</p>
<p><small>출처: 한국농수산식품유통공사(aT) 일별 소매가격(서울, 상품 등급), 시장박사 현장 조사. 대형마트 가격은 aT가 조사하는 서울 대형유통업체들의 가운데 값이에요. 실제 가격은 가게·크기·시간대마다 달라요.</small></p>
</main></body></html>'''
        os.makedirs(os.path.join(site, 'price', i['id']), exist_ok=True)
        open(os.path.join(site, 'price', i['id'], 'index.html'), 'w', encoding='utf-8').write(body)

    # 첫 화면 요약 (자바스크립트가 켜지면 숨김)
    cheap = sorted([i for i in live if F[i['id']]['vs'] is not None and F[i['id']]['vs'] <= -5], key=lambda i: -W.get(i['id'], 0))
    mart = [i for i in live if F[i['id']]['vs'] is not None and F[i['id']]['vs'] >= 5]
    li = lambda i: f'<li><a href="price/{i["id"]}/">{E(i["name"])}</a> {E(i["unit"])}: 시장 {won(F[i["id"]]["b"])}, 마트 {won(F[i["id"]]["m"])}</li>'
    ssr = f'''<section id="ssr"><h1>시장박사: 장 보기 전에, 오늘 시장이 싼지 확인해요</h1>
<p>서울 강동구 길동복조리시장·둔촌역전통시장·암사종합시장의 채소·과일 가격을 서울 대형마트와 비교해 알려드려요. {day} 조사 기준이에요.</p>
<h2>이번 주 시장에서 사면 좋은 것</h2><ul>{''.join(li(i) for i in cheap)}</ul>
<h2>이번 주 마트가 더 싼 것</h2><ul>{''.join(li(i) for i in mart)}</ul>
<h2>전체 품목 가격</h2><ul>{''.join(f'<li><a href="price/{i["id"]}/">{E(i["name"])} 가격</a></li>' for i in live)}</ul></section>'''
    ds = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": "시장박사", "url": cfg['site'] + '/', "inLanguage": "ko"},
        {"@type": "Dataset", "name": "강동구 전통시장 vs 대형마트 채소·과일 가격", "description": "길동복조리시장과 서울 대형마트의 채소·과일 소매가격 비교. 평일마다 갱신.",
         "url": cfg['site'] + '/', "dateModified": d.isoformat(), "spatialCoverage": "서울특별시 강동구",
         "creator": {"@type": "Organization", "name": "시장박사"},
         "isBasedOn": "한국농수산식품유통공사(aT) 일별 소매가격", "inLanguage": "ko"}]}
    idx = os.path.join(site, 'index.html')
    s = open(idx, encoding='utf-8').read()
    s = s.replace('<main><div class="wrap">', '<main><div class="wrap">\n' + ssr, 1)
    s = s.replace('</head>', f'<script type="application/ld+json">{json.dumps(ds, ensure_ascii=False)}</script>\n<link rel="canonical" href="{cfg["site"]}/">\n<style>.js #ssr{{display:none}}</style>\n<script>document.documentElement.classList.add("js")</script>\n</head>', 1)
    open(idx, 'w', encoding='utf-8').write(s)

    # sitemap, robots, llms.txt
    urls = [cfg['site'] + '/'] + [f"{cfg['site']}/price/{i['id']}/" for i in live]
    open(os.path.join(site, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        ''.join(f'<url><loc>{u}</loc><lastmod>{d.isoformat()}</lastmod><changefreq>daily</changefreq></url>\n' for u in urls) + '</urlset>\n')
    open(os.path.join(site, 'robots.txt'), 'w').write(f"User-agent: *\nAllow: /\n\nSitemap: {cfg['site']}/sitemap.xml\n")
    llms = [f"# 시장박사", "", "> 서울 강동구 전통시장(길동복조리시장, 둔촌역전통시장, 암사종합시장)의 채소·과일 가격을 서울 대형마트와 비교해, 장 보기 전에 어디서 사는 게 싼지 알려주는 서비스.", "",
            f"- 기준일: {day} (한국농수산식품유통공사 aT 일별 소매가격, 평일 갱신)", "- 시장 가격: 길동복조리시장 aT 조사값, 둔촌·암사는 현장 조사(2026년 12월 21일부터)", "- 마트 가격: aT가 조사하는 서울 대형유통업체 가격의 가운데 값", "", "## 품목별 가격"]
    for i in live:
        f = F[i['id']]
        llms.append(f"- [{i['name']} 가격]({cfg['site']}/price/{i['id']}/): {i['unit']} 시장 {won(f['b']) if f['b'] else '—'}, 마트 {won(f['m']) if f['m'] else '—'}. {verdict(i['name'], f)}")
    open(os.path.join(site, 'llms.txt'), 'w', encoding='utf-8').write('\n'.join(llms) + '\n')
    return len(live)
