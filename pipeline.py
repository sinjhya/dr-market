"""시장박사 데이터 수집과 페이지 빌드.
aT 일별 소매가격(서울)을 품목마다 약 13개월치 받아서
data.json(최근 가격), year.json(1년 시장-마트 차이), news.json(자동 소식)을 만들고
template.html에 넣어 site/index.html을 만든다.
사용: python pipeline.py [YYYYMMDD]   (기본: 오늘)
"""
import sys, os, json, time, statistics as st, datetime as dt
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kamis import get

ITEMS = [('cabbage','배추',200,211,'채소',0),('leek','대파',200,246,'채소',0),('radish','무',200,231,'채소',0),('onion','양파',200,245,'채소',0),
('garlic','깐마늘',200,258,'채소',0),('tomato','토마토',200,225,'채소',0),('potato','감자',100,152,'채소',0),('cucumber','오이',200,223,'채소',0),
('lettuce','상추',200,214,'채소',0),('pepper','풋고추',200,242,'채소',0),('paprika','파프리카',200,256,'채소',0),('zucchini','애호박',200,224,'채소',0),
('jjokpa','쪽파',200,246,'채소',0),('oyster','느타리버섯',300,315,'버섯',0),('enoki','팽이버섯',300,316,'버섯',0),('king','새송이버섯',300,317,'버섯',0),('apple','사과',400,411,'과일',0),
('spinach','시금치',200,213,'채소',1),('sweetpotato','고구마',100,151,'채소',1),('tangerine','감귤',400,415,'과일',1),('strawberry','딸기',200,226,'과일',1),('hallabong','한라봉',400,439,'과일',1)]
W = {'apple':2.3,'tangerine':1.8,'strawberry':1.5,'cabbage':1.3,'tomato':1.3,'garlic':1.3,'sweetpotato':1.0,'leek':.9,'onion':.7,'lettuce':.6,'radish':.6,'potato':.6,'cucumber':.6,'pepper':.6,'paprika':.6,'zucchini':.5,'spinach':.3,'jjokpa':.3,'oyster':.3,'enoki':.3,'king':.3}
PREF = {'pepper':'풋고추(녹광 등)','lettuce':'청','leek':'대파','jjokpa':'쪽파'}
PROBE = {}

def grp(n):
    if n == '복조리': return 'bokjori'
    if n == '경동': return 'gyeongdong'
    if n.endswith('-유통'): return 'mart'
    return None

def monday(s):
    d = dt.datetime.strptime(s, '%Y%m%d').date()
    return (d - dt.timedelta(days=d.weekday())).isoformat()

def fetch(c, i, d1, d2):
    for t in range(5):
        try: return get(c, i, d1, d2, {'cond[se_cd::EQ]':'01','cond[sgg_cd::EQ]':'1101'})
        except Exception as ex:
            last = f'{type(ex).__name__} {str(ex)[:150]}'
            print('  retry', last, flush=True); time.sleep(5)
            if t >= 2 and 'timed out' in str(ex): break
    print(f'::warning title=aT 수집 실패::{c}-{i} {last}', flush=True)
    raise RuntimeError('fetch failed')

def fetch_nat(c, i, d1, d2):
    for t in range(4):
        try: return get(c, i, d1, d2, {'cond[se_cd::EQ]':'01'})
        except Exception as ex:
            print('  retry nat', type(ex).__name__, flush=True); time.sleep(5)
    raise RuntimeError('national fetch failed')

def national(data, END):
    """전체 품목 × 전국 지역 최근 가격 (표시 단위로 환산)"""
    import catalog
    e = dt.datetime.strptime(END, '%Y%m%d').date()
    d1 = (e - dt.timedelta(days=24)).strftime('%Y%m%d')
    try:
        od = json.load(open(os.path.join(HERE, 'data', 'data.json')))
        old = od.get('regions') or {} if od.get('catalog') else {}
    except Exception: old = {}
    REG, codes, ok = {}, defaultdict(list), set()
    for row in catalog.C: codes[(row[3], row[4])].append(row)
    for (c, i), rows in codes.items():
        try: nat = fetch_nat(c, i, d1, END)
        except Exception as ex:
            print('  national failed', c, i, ex, flush=True); continue
        for iid, name, grp_, _, _, vr, gr, raw, disp, f, _b in rows:
            xs = [x for x in nat if (vr == '*' or x['vrty_nm'] == vr) and (x['unit_sz'] or '') + x['unit'] == raw
                  and ((gr == '*') or (x['grd_nm'] == gr) or (gr is None and x['grd_nm'] in ('상품', '-')))]
            if not xs: continue
            ok.add(iid)
            by = defaultdict(list)
            for x in xs: by[x['sgg_nm']].append(x)
            for reg, rr in by.items():
                ds = sorted({x['exmn_ymd'] for x in rr}); cd, pd = set(ds[-5:]), set(ds[-10:-5])
                kind = lambda x: 'a' if not x['mrkt_nm'] else ('m' if '유통' in x['mrkt_nm'] else 't')
                o = {}
                for k in ('t', 'm', 'a'):
                    cv = [float(x['exmn_dd_prc']) * f for x in rr if x['exmn_ymd'] in cd and kind(x) == k]
                    pv = [float(x['exmn_dd_prc']) * f for x in rr if x['exmn_ymd'] in pd and kind(x) == k]
                    if cv: o[k] = int(round(st.median(cv), -1))
                    if pv: o[k + 'p'] = int(round(st.median(pv), -1))
                    if k == 'm' and cv: o['mLo'], o['mHi'] = int(round(min(cv), -1)), int(round(max(cv), -1))
                tn = sorted({x['mrkt_nm'] for x in rr if x['mrkt_nm'] and '유통' not in x['mrkt_nm']})
                if tn: o['tn'] = tn
                if o: REG.setdefault(reg, {})[iid] = o
        print('  national', name, len(nat), flush=True)
    cities = sorted({r for r in REG if r not in set(catalog.SIDO.values()) and r != '전국'})
    for city, sido in catalog.SIDO.items():
        if sido in REG: REG.setdefault(city, {})
    for city in list(REG):
        sido = catalog.SIDO.get(city, city)
        if sido != city and sido in REG:
            for iid, o in REG[sido].items(): REG[city].setdefault(iid, o)
    for r in list(REG):
        if r in set(catalog.SIDO.values()) or r == '전국': del REG[r]
    for r, items in old.items():  # 이번에 못 받은 품목은 지난 값 유지
        for iid, o in items.items():
            if iid not in ok: REG.setdefault(r, {}).setdefault(iid, o)
    order = ['서울', '부산', '대구', '인천', '광주', '대전', '울산', '세종']
    data['regions'] = REG
    data['regionList'] = sorted(REG, key=lambda r: (order.index(r) if r in order else 99, r))
    data['catalog'] = [dict(id=r[0], name=r[1], g=r[2], u=r[8], b=list(r[10])) for r in catalog.C]
    data['groups'] = catalog.G
    data['fav'] = [x for x in catalog.FAV if any(r[0] == x for r in catalog.C)]

def main():
    END = sys.argv[1] if len(sys.argv) > 1 else dt.date.today().strftime('%Y%m%d')
    e = dt.datetime.strptime(END, '%Y%m%d').date()
    start = e - dt.timedelta(days=400)
    halves = [(start, start + dt.timedelta(days=200)), (start + dt.timedelta(days=201), e)]
    data = {'items': [], 'end': None}; year = {}; prices = {}; alldates = set()
    for iid, name, c, i, cat, season in ITEMS:
        r = []
        for a, b in halves: r += fetch(c, i, a.strftime('%Y%m%d'), b.strftime('%Y%m%d'))
        r = [x for x in r if x['grd_nm'] in ('상품','M과') and grp(x['mrkt_nm'])]
        if iid in PREF:
            r = [x for x in r if PREF[iid] in (x['vrty_nm'] or '')]
        recent_from = (e - dt.timedelta(days=34)).strftime('%Y%m%d')
        rr = [x for x in r if x['exmn_ymd'] >= recent_from]
        if not rr:
            print('none', name); data['items'].append(dict(id=iid, name=name, cat=cat, season=bool(season))); continue
        cnt = Counter((x['vrty_nm'],x['unit'],x['unit_sz']) for x in rr if x['mrkt_nm']=='복조리') or Counter((x['vrty_nm'],x['unit'],x['unit_sz']) for x in rr if grp(x['mrkt_nm'])=='mart')
        k = cnt.most_common(1)[0][0]
        unit = (k[2] or '1') + k[1]
        rr = [x for x in rr if (x['vrty_nm'],x['unit'],x['unit_sz']) == k]
        days = sorted({x['exmn_ymd'] for x in rr}); alldates |= set(days)
        wk = defaultdict(lambda: defaultdict(list))
        for x in rr: wk[monday(x['exmn_ymd'])][grp(x['mrkt_nm'])].append(float(x['exmn_dd_prc']))
        weeks = []
        for mon in sorted(wk):
            g = wk[mon]; row = {'w': mon}
            for k2, v in g.items(): row[k2] = round(st.median(v))
            if g.get('mart'): row['martLo'] = round(min(g['mart'])); row['martHi'] = round(max(g['mart']))
            weeks.append(row)
        def agg(ds):
            g = defaultdict(list)
            for x in rr:
                if x['exmn_ymd'] in ds: g[grp(x['mrkt_nm'])].append(float(x['exmn_dd_prc']))
            o = {k2: round(st.median(v)) for k2, v in g.items()}
            if g.get('mart'): o['martLo'] = round(min(g['mart'])); o['martHi'] = round(max(g['mart']))
            o['from'] = min(ds) if ds else None; o['to'] = max(ds) if ds else None
            return o
        cur = agg(set(days[-5:])); prv = agg(set(days[-10:-5]))
        data['items'].append(dict(id=iid, name=name, variety=k[0] if k[0] != name else '', cat=cat, season=bool(season), unit=unit, lastDay=days[-1], cur=cur, prv=prv, weeks=weeks[-6:]))
        # 1년치: 같은 단위끼리 주별 가운데 값
        # 같은 단위, 같은 품종끼리 (배추·무는 철마다 품종 이름이 바뀌어서 단위만 맞춤)
        ry = [x for x in r if (x['unit_sz'] or '1') + x['unit'] == unit and (iid in ('cabbage', 'radish') or x['vrty_nm'] == k[0])]
        yw = defaultdict(lambda: defaultdict(list))
        for x in ry: yw[monday(x['exmn_ymd'])][grp(x['mrkt_nm'])].append(float(x['exmn_dd_prc']))
        ser = []
        for mon in sorted(yw):
            g = yw[mon]
            ser.append([mon, st.median(g['bokjori']) if g['bokjori'] else None, st.median(g['mart']) if g['mart'] else None,
                        st.median(g['bokjori'] + g['gyeongdong']) if (g['bokjori'] or g['gyeongdong']) else None])
        prices[iid] = ser
        y0 = (e - dt.timedelta(days=e.weekday() + 7*52)).isoformat()
        gaps = [[m[5:], round((t/mk - 1)*100, 1)] for m, b, mk, t in ser if m >= y0 and t and mk]
        if gaps:
            lab = ['trad' if x <= -5 else 'mart' if x >= 5 else 'same' for _, x in gaps]
            cn = Counter(lab); dom = cn.most_common(1)[0][0]
            year[iid] = {'n': len(gaps), 'trad': cn['trad'], 'same': cn['same'], 'mart': cn['mart'], 'dom': dom,
                         'chg': sum(1 for a, b in zip(lab, lab[1:]) if a != b), 'g': gaps}
        print(name, unit, len(ser), 'weeks', flush=True)
    data['end'] = max(alldates) if alldates else END
    national(data, END)
    news = make_news(data, prices)
    os.makedirs(os.path.join(HERE, 'data'), exist_ok=True)
    for f, o in [('data.json', data), ('year.json', year), ('news.json', news)]:
        json.dump(o, open(os.path.join(HERE, 'data', f), 'w'), ensure_ascii=False)
    build()

def make_news(data, P):
    D = {i['id']: i for i in data['items']}
    end = data['end']; e = dt.date(int(end[:4]), int(end[4:6]), int(end[6:]))
    wk0 = (e - dt.timedelta(days=e.weekday() + 7)).isoformat()
    h6 = (e - dt.timedelta(days=e.weekday() + 7 + 26*7)).isoformat()
    YS = {}; F = {'drop': [], 'low': [], 'streak': []}
    for iid, ser in P.items():
        it = D.get(iid) or {}; c = it.get('cur') or {}; p = it.get('prv') or {}
        b = c.get('bokjori'); m = c.get('mart')
        if not b: continue
        hist = [x for x in ser if x[1]]
        past = [x[1] for x in hist if h6 <= x[0] < wk0]
        rank = sum(v < b for v in past) / len(past) if len(past) >= 12 else None
        last4 = [x[1] for x in hist if x[0] < wk0][-4:]; stale = len(set(last4)) <= 1
        streak = 0
        for w in reversed(hist):
            if w[2] and w[1] <= w[2] * .95: streak += 1
            else: break
        YS[iid] = {'rank': round(rank, 3) if rank is not None else None, 'lo': min(past) if past else None, 'hi': max(past) if past else None, 'stale': stale, 'streak': streak}
        bc = (b / p['bokjori'] - 1) * 100 if p.get('bokjori') else None
        gap = (b / m - 1) * 100 if m else 0
        if bc is not None and bc <= -15: F['drop'].append((-bc, {'t': 'drop', 'id': iid, 'pct': round(-bc)}))
        if rank is not None and rank <= .10 and not stale and m and b <= m * 1.05: F['low'].append((W.get(iid, 0), {'t': 'low', 'id': iid}))
        if streak >= 4: F['streak'].append((streak * 100 - gap, {'t': 'streak', 'id': iid, 'n': streak}))
    for k in F: F[k].sort(key=lambda x: -x[0])
    out = []; used = set()
    while len(out) < 5:
        added = False
        for k in ['drop', 'low', 'streak']:
            for s, f in list(F[k]):
                F[k].remove((s, f))
                if f['id'] in used: continue
                out.append(f); used.add(f['id']); added = True; break
            if len(out) >= 5: break
        if not added: break
    return {'auto': out, 'ys': YS}

def cfg():
    f = os.path.join(HERE, 'data', 'config.json')
    return json.load(open(f)) if os.path.exists(f) else {}

def analytics():
    c = cfg()
    ga, cl = c.get('ga', ''), c.get('clarity', '')
    out = ''
    if ga:
        out += f'<script async src="https://www.googletagmanager.com/gtag/js?id={ga}"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag("js",new Date());gtag("config","{ga}",{{send_page_view:false}});</script>\n'
    if cl:
        out += f'<script>(function(c,l,a,r,i,t,y){{c[a]=c[a]||function(){{(c[a].q=c[a].q||[]).push(arguments)}};t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);}})(window,document,"clarity","script","{cl}");</script>\n'
    return out

def name_grams(name):
    """상품명에서 총 무게(g). '350g, 1개' → 350, '2개, 200g' → 400, 없으면 None"""
    import re
    m = re.search(r'(\d+(?:\.\d+)?)\s*(kg|g)(?![a-z])', name, re.I)
    if not m: return None
    g = float(m.group(1)) * (1000 if m.group(2).lower() == 'kg' else 1)
    n = [int(x) for x in re.findall(r',\s*(\d+)\s*(?:개|팩|봉|봉지)(?=\s*(?:,|$))', name)]
    return g * max(n + [1])

def coupang_from_csv():
    """coupang/daily/YYYYMMDD.csv 들 → data/coupang.json (품목별 최신값) + data/coupang_history.json"""
    import csv, glob, math, catalog
    try: seoul = json.load(open(os.path.join(HERE, 'data', 'data.json')))['regions']['서울']
    except Exception: seoul = {}
    spec = {r['id']: r for r in csv.DictReader(open(os.path.join(HERE, 'coupang', '목록.csv'), encoding='utf-8-sig'))}
    latest, hist, bad = {}, defaultdict(dict), []
    for f in sorted(glob.glob(os.path.join(HERE, 'coupang', 'daily', '*.csv'))):
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            iid = (r.get('id') or '').strip()
            if iid not in spec: continue
            if not (r.get('가격') or '').strip():
                if (r.get('상품명') or '').strip() == '없음': latest.pop(iid, None)  # 맞는 상품이 없다고 확인 → 예전 값도 내림
                continue
            sp = spec[iid]
            d = (r.get('조사일') or '').strip()[:8] or os.path.basename(f)[:8]
            fn = os.path.basename(f)[:-4]
            hh = ((r.get('조사시각') or '').strip() or (fn.split('-')[1] if '-' in fn else '00')).zfill(2)[:2]
            key = d + hh
            try: price = float(r['가격'].replace(',', '').replace('원', '')); amt = float(r['용량'].replace(',', ''))
            except (ValueError, KeyError, AttributeError): bad.append((d, iid, '숫자 아님')); continue
            unit, grams = (r.get('용량단위') or '').strip(), None
            if iid in catalog.PIECE:
                grams = amt if unit == 'g' else name_grams(r.get('상품명') or '')
                if grams: amt, unit = grams / catalog.PIECE[iid], sp['기준단위']
            if unit != sp['기준단위']: bad.append((d, iid, '단위 다름: ' + (r.get('용량단위') or ''))); continue
            if price <= 0 or amt <= 0: bad.append((d, iid, '0 이하')); continue
            unitp = round(price / (amt / float(sp['기준량'])), -1)
            prev = [v for k, v in sorted(hist[iid].items()) if k < key]
            at = seoul.get(iid, {}); ref = at.get('m') or at.get('t') or at.get('a')
            fixed = bool(prev and ref and unitp > 0 and abs(math.log(unitp / ref)) < abs(math.log(prev[-1] / ref)))  # aT 가격에 더 가까워졌으면 바로잡은 값
            if prev and not fixed and not (0.6 <= unitp / prev[-1] <= 1.67): bad.append((d, iid, f'급변 {prev[-1]:.0f}→{unitp:.0f}, 보류')); continue
            hist[iid][key] = unitp
            if iid not in latest or key >= latest[iid]['date'] + latest[iid]['time']:
                latest[iid] = {'name': (r.get('상품명') or '').strip(), 'price': int(price), 'amount': amt, 'kind': sp['기준단위'],
                               'q': sp['검색어'], 'date': d, 'time': hh, 'url': (r.get('상품링크') or '').strip()}
                if grams: latest[iid]['g'] = round(grams)
    dates = [v['date'] for v in latest.values()]
    json.dump({'date': max(dates) if dates else '', 'items': latest}, open(os.path.join(HERE, 'data', 'coupang.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump(hist, open(os.path.join(HERE, 'data', 'coupang_history.json'), 'w'), ensure_ascii=False)
    json.dump(bad, open(os.path.join(HERE, 'data', 'coupang_rejected.json'), 'w'), ensure_ascii=False, indent=1)
    print('coupang items', len(latest), 'rejected', len(bad))
    sm = os.environ.get('GITHUB_STEP_SUMMARY')
    if sm:
        from datetime import date
        new = sorted({k for h in hist.values() for k in h})[-1:] or ['']
        today_n = sum(1 for h in hist.values() if new[0] in h)
        stale = [i for i, v in latest.items() if (date.today() - date(int(v['date'][:4]), int(v['date'][4:6]), int(v['date'][6:8]))).days > 14]
        L = ['## 쿠팡 가격 반영 결과', '', f'- 가장 최근 조사 **{new[0][:8]} {new[0][8:]}시**: {today_n}개 반영',
             f'- 화면에 쓰는 품목 {len(latest) - len(stale)}개 / 전체 {len(spec)}개 (14일 지나 숨긴 품목 {len(stale)}개)', f'- 제외된 값 {len(bad)}개', '']
        if bad:
            L += ['| 조사일 | id | 이유 |', '|---|---|---|'] + [f'| {d} | {i} | {w} |' for d, i, w in bad[-30:]]
        open(sm, 'a').write('\n'.join(L) + '\n')
    for x in bad[-20:]: print('  ::warning::쿠팡 제외', *x)

def build():
    coupang_from_csv()
    j = lambda f: json.dumps(json.load(open(os.path.join(HERE, 'data', f))), ensure_ascii=False).replace('<', '\\u003c')
    t = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
    ic = open(os.path.join(HERE, 'ic.js'), encoding='utf-8').read()
    out = (t.replace('/*IC*/', ic).replace('/*DATA*/null', j('data.json')).replace('/*SURVEY*/null', j('survey.json'))
            .replace('/*YEAR*/{}', j('year.json')).replace('/*NEWS*/null', j('news.json')).replace('/*CP*/null', j('coupang.json'))
            .replace('%SITE%', (os.environ.get('SITE_URL') or 'https://sinjhya.github.io/dr-market').rstrip('/'))
            .replace('<!--ANALYTICS-->', analytics())
            .replace("/*CHAT*/''", json.dumps(cfg().get('chat', ''))).replace('/*CHATURL*/', cfg().get('chat', '#')))
    os.makedirs(os.path.join(HERE, 'site'), exist_ok=True)
    open(os.path.join(HERE, 'site', 'index.html'), 'w', encoding='utf-8').write(out)
    import seo
    c = cfg(); c['site'] = (os.environ.get('SITE_URL') or 'https://sinjhya.github.io/dr-market').rstrip('/')
    c['_analytics'] = analytics().replace('send_page_view:false', 'send_page_view:true')
    ld = lambda f: json.load(open(os.path.join(HERE, 'data', f)))
    n = seo.build_static(HERE, os.path.join(HERE, 'site'), ld('data.json'), ld('year.json'), ld('news.json'), c)
    print(f'static pages: {n}')
    print('built site/index.html')

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'build': build()
    else: main()
