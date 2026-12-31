"""달마다의 측정 파일을 같은 구간끼리 이어 data/result.json을 만든다."""
import collections
import csv
import datetime as dt
import io
import json
import re
from pathlib import Path
from statistics import median

HERE = Path(__file__).parent
BAD = 200                       # 이 값을 넘으면 공단의 '매우나쁨'
WINTER = ('12', '01', '02', '03')
D = collections.defaultdict


def read(path):
    raw = path.read_bytes()
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp949', 'replace')
    for r in csv.DictReader(io.StringIO(text, newline='')):
        yield {re.sub(r'\(.*?\)|\s', '', k): (v or '').strip() for k, v in r.items() if k}


def day(text, year):
    """어떤 파일은 연도 없이 '03-09'로 적혀 있어 파일 이름의 연도를 붙인다."""
    return f'{year}-{text[:5]}' if re.match(r'\d\d-\d\d', text) else text[:10]


def start(address):
    """시작점의 지번. 끝의 지목(도, 전, 답…)과 빈칸은 파일마다 달라 지운다."""
    return re.sub(r'(?<=\d)[가-힣]+$', '', re.sub(r'\s', '', address))


def load():
    """측정 {(구간, 날짜, 시각): 값}과, 구간마다 하루의 가장 큰 값 {구간: {날짜: 값}}"""
    rows = {}
    for f in sorted((HERE / 'work/months').glob('*.raw')):
        for r in read(f):
            try:
                v = float(r['재비산먼지평균농도'])
            except ValueError:
                continue
            rows[(r['지역'], r['지역명'], r['도로명'], start(r['시작점'])), day(r['측정일자'], f.name[:4]), r['측정시간'][:5]] = (v, r['오염범례'])
    seg = D(dict)
    for (s, d, _), (v, _) in rows.items():
        seg[s][d] = max(v, seg[s].get(d, 0))
    return rows, seg


def again(seg, limit=BAD, least=0, months=None, since='2017', until='9'):
    """바로 다음 측정(400일 안)도 넘은 수: [앞이 넘음, 또 넘음, 앞이 안 넘음, 이번엔 넘음]"""
    c = [0] * 4
    for q in seg.values():
        ds = sorted(q)
        for a, b in zip(ds, ds[1:]):
            gap = (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days
            if least <= gap <= 400 and since <= b < until and (not months or b[5:7] in months):
                i = 0 if q[a] > limit else 2
                c[i] += 1; c[i + 1] += q[b] > limit
    return c


def within(seg, since='2017', until='9'):
    """같은 시군구에서 같은 달에 잰 길끼리만 견준다: [앞이 넘음, 또 넘음, 같은 무리의 안 넘었던 길에 맞춘 기대]. 계절이나 도시 탓인지 보려는 것."""
    g = D(lambda: [0] * 4)
    for s, q in seg.items():
        ds = sorted(q)
        for a, b in zip(ds, ds[1:]):
            if since <= b < until and (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days <= 400:
                i = 0 if q[a] > BAD else 2
                k = g[s[0], s[1], b[:7]]
                k[i] += 1; k[i + 1] += q[b] > BAD
    m = [x for x in g.values() if x[0] and x[2]]
    return [sum(x[0] for x in m), sum(x[1] for x in m), round(sum(x[0] * x[3] / x[2] for x in m), 1)]


def last5(seg, since='2017', until='9'):
    """앞선 다섯 번 가운데 넘은 횟수마다 [측정, 이번에 넘음]"""
    c = [[0, 0] for _ in range(6)]
    for q in seg.values():
        ds = sorted(q)
        for i in range(5, len(ds)):
            if since <= ds[i] < until and (dt.date.fromisoformat(ds[i]) - dt.date.fromisoformat(ds[i - 1])).days <= 400:
                k = c[sum(q[x] > BAD for x in ds[i - 5:i])]
                k[0] += 1; k[1] += q[ds[i]] > BAD
    return c


PERIODS = {'2017~2020년': ('2017', '2021'), '2021~2022년': ('2021', '2023'), '2023~2024년': ('2023', '2025'), '2025~2026년': ('2025', '2027')}


def periods(seg):
    """해가 갈수록 매우나쁨이 줄어, 여러 해를 합친 비율은 요즘보다 높다. 시기마다 따로 센다."""
    return {k: {'again': again(seg, since=a, until=b), 'within': within(seg, a, b), 'last5': last5(seg, a, b)} for k, (a, b) in PERIODS.items()}


def trial(seg):
    """2023~2025년에 세 번 넘게 잰 구간을 넘은 횟수로 나누고, 2026년에 어땠는지 본다: {묶음: [구간, 2026년 측정, 넘음]}"""
    out = {k: [0, 0, 0] for k in ('없음', '한 번', '두 번 이상')}
    for q in seg.values():
        old = [v for d, v in q.items() if '2023' <= d[:4] <= '2025']
        new = [v for d, v in q.items() if d[:4] == '2026']
        if len(old) >= 3 and new:
            n = sum(v > BAD for v in old)
            k = out['없음' if n == 0 else '한 번' if n == 1 else '두 번 이상']
            k[0] += 1; k[1] += len(new); k[2] += sum(v > BAD for v in new)
    return out


def roads(seg):
    """찾아보기: {지역 시군구: [[도로, 2023년부터 잰 날, 넘은 날, 가운데값, 가장 큰 값, 마지막 날, 마지막 값]]}. 방향과 구간이 여럿이면 합친다."""
    g = D(dict)
    for s, q in seg.items():
        for d, v in q.items():
            if d >= '2023':
                k = g[f'{s[0]} {s[1]}', s[2]]
                k[d] = max(v, k.get(d, 0))
    out = D(list)
    for (area, road), q in g.items():
        if len(q) >= 3:
            v, z = list(q.values()), max(q)
            out[area].append([road, len(v), sum(x > BAD for x in v), round(median(v)), round(max(v)), z, round(q[z])])
    return {a: sorted(r, key=lambda x: (-x[2] / x[1], -x[3])) for a, r in sorted(out.items())}


def summary(rows, seg):
    month, year, spring = D(lambda: [0, 0]), D(lambda: [0, 0]), D(lambda: [0, 0])  # spring: 해마다의 1~3월만. 달이 다르면 해끼리 견줄 수 없다
    for (_, d, _), (v, _) in rows.items():
        year[d[:4]][0] += 1; year[d[:4]][1] += v > BAD
        if d[5:7] in WINTER[1:]:
            spring[d[:4]][0] += 1; spring[d[:4]][1] += v > BAD
        if d >= '2021':
            month[d[5:7]][0] += 1; month[d[5:7]][1] += v > BAD
    return {'n': len(rows), 'last': max(d for _, d, _ in rows), 'month': dict(sorted(month.items())), 'year': dict(sorted(year.items())), '1~3월': dict(sorted(spring.items())),
            'again': {'전체': again(seg), '60일 넘게 떨어짐': again(seg, least=60), '2023년부터': again(seg, since='2023'), '12~3월': again(seg, months=WINTER),
                      '4~11월': again(seg, months=[f'{m:02}' for m in range(4, 12)]), '150 기준': again(seg, 150)},
            'within': within(seg), 'last5': last5(seg), 'last5_23': last5(seg, '2023'), 'period': periods(seg), 'trial': trial(seg), 'roads': roads(seg)}


if __name__ == '__main__':
    rows, seg = load()
    d = summary(rows, seg)
    (HERE / 'data').mkdir(exist_ok=True)
    (HERE / 'data/result.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    wrong = sum((v > BAD) != (g == '매우나쁨') for v, g in rows.values())
    print({k: v for k, v in d.items() if k != 'roads'}, '\n시군구', len(d['roads']), '도로', sum(map(len, d['roads'].values())), '범례와 어긋남', wrong)
    for a in ('인천 서구', '서울 양천구'):
        print(a, d['roads'].get(a, [])[:4])
