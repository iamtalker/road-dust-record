import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import build

D = json.loads((ROOT / 'data/result.json').read_text(encoding='utf-8'))
PAGE = (ROOT / 'index.html').read_text(encoding='utf-8')
README = (ROOT / 'README.md').read_text(encoding='utf-8')


class Rules(unittest.TestCase):
    def test_day_and_start(self):
        self.assertEqual((build.day('03-09', '2020'), build.day('2026-11-02', '2026')), ('2020-03-09', '2026-11-02'))
        self.assertEqual(build.start('경기도 성남시 분당구 야탑동 210-2 도'), build.start('경기도 성남시 분당구 야탑동 210-2도'))

    def test_again(self):
        seg = {'a': {'2020-01-01': 300, '2020-01-05': 250, '2020-06-01': 10}, 'b': {'2020-01-01': 200, '2022-01-01': 300}}
        self.assertEqual(build.again(seg), [2, 1, 0, 0])       # 200은 넘은 것이 아니고, 두 해 떨어진 것은 세지 않는다
        self.assertEqual(build.again(seg, least=60), [1, 0, 0, 0])

    def test_within(self):
        s = lambda i: ('가', '나', f'{i}로', '1')
        seg = {s(1): {'2020-01-01': 300, '2020-02-01': 300}, s(2): {'2020-01-01': 1, '2020-02-02': 300}, s(3): {'2020-01-01': 1, '2020-02-03': 1},
               s(4): {'2020-03-01': 300, '2020-04-01': 300}}  # 넷째는 같은 달에 견줄 길이 없어 빠진다
        self.assertEqual(build.within(seg), [1, 1, .5])

    def test_last5(self):
        seg = {'a': {f'2020-0{i}-01': 300 if i in (1, 6) else 10 for i in range(1, 7)}}
        self.assertEqual(build.last5(seg)[1], [1, 1])

    def test_trial(self):
        old = {'2023-01-01': 300, '2024-01-01': 300, '2025-01-01': 1}
        self.assertEqual(build.trial({'a': old | {'2026-01-01': 201}, 'b': old})['두 번 이상'], [1, 1, 1])


class Numbers(unittest.TestCase):
    def test_tables(self):
        for k, (a, b, c, e) in D['again'].items():
            self.assertIn(f'| {k} | {100*b/a:.0f}% ({b:,}/{a:,}) | {100*e/c:.1f}% ({e:,}/{c:,}) |', README)
        for i, (n, c) in enumerate(D['last5']):
            self.assertIn(f'| {i}번 | {100*c/n:.1f}% ({c:,}/{n:,}) |', README)

    def test_text(self):
        t = D['trial']; pc = lambda k: f'{100*t[k][2]/t[k][1]:.1f}'
        self.assertEqual((t['두 번 이상'][0], t['두 번 이상'][2], sum(x[2] for x in t.values())), (77, 36, 120))
        self.assertEqual(round(100 * 77 / sum(x[0] for x in t.values())), 4)
        self.assertEqual([pc(k) for k in ('두 번 이상', '한 번', '없음')], ['7.7', '1.9', '0.6'])
        y = {k: f'{100*c/n:.1f}' for k, (n, c) in D['year'].items()}; m = {k: f'{100*c/n:.1f}' for k, (n, c) in D['month'].items()}
        self.assertEqual((y['2021'], y['2026'], m['01'], m['08']), ('7.6', '1.1', '10.9', '0.8'))
        r = lambda k, i: 100 * D['again'][k][i + 1] / D['again'][k][i]
        self.assertEqual([f'{r(k, i):.1f}' for k in ('전체', '2023년부터', '60일 넘게 떨어짐') for i in (0, 2)], ['37.2', '2.7', '20.4', '1.3', '21.7', '2.9'])
        self.assertEqual(sum(n for n, _ in D['year'].values()), D['n'])
        self.assertIn(f"{D['n']:,}건", PAGE); self.assertIn(f"{D['n']:,}건", README)

    def test_years_in_same_months(self):
        s = {y: int(100 * c / n + .5) for y, (n, c) in D['1~3월'].items()}
        self.assertIn(', '.join(f'{y}년 {s[y]}%' for y in map(str, range(2021, 2027))) + '입니다', PAGE)
        old = [s[y] for y in map(str, range(2017, 2021))]
        for t in (PAGE, README):
            self.assertIn(f'{min(old)}~{max(old)}% 사이', t)
        self.assertIn(f"2021년 {s['2021']}%, 2023년 {s['2023']}%, 2026년 {s['2026']}%", README)

    def test_within_text(self):
        a, b, c = D['within']
        self.assertEqual((f'{100*b/a:.0f}', f'{100*c/a:.0f}'), ('35', '11'))
        self.assertIn(f'35%({b:,}/{a:,})', README)

    def test_periods(self):
        for k, v in D['period'].items():
            (a, b, c, e), (n, o, x) = v['again'], v['within']
            self.assertIn(f'| {k} | {100*b/a:.1f}% ({b:,}/{a:,}) | {100*e/c:.1f}% | {100*o/n:.1f}%와 {100*x/n:.1f}% |', README)
            self.assertTrue(2.4 < o / x < 4)              # '두세 배에서 네 배 사이'
        for i in range(4):                                 # 시기를 더하면 모든 해가 된다
            self.assertEqual(sum(v['again'][i] for v in D['period'].values()), D['again']['전체'][i])
        p = [100 * v['again'][1] / v['again'][0] for v in D['period'].values()]
        self.assertEqual([f'{x:.0f}' for x in p], ['47', '32', '25', '15'])
        for t in ('2017~2020년에는 47%, 2021~2022년에는 32%, 2023~2024년에는 25%', '2025~2026년에 다음 측정에서도 15%', '아니었던 길은 1.1%', '14%와 4%로'):
            self.assertIn(t, PAGE)
        q = D['last5_23']; three = [sum(x[i] for x in q[3:]) for i in (0, 1)]
        self.assertEqual(three, [153, 39]); self.assertEqual(q[5][0], 10)
        self.assertEqual([f'{100*c/n:.1f}' for n, c in q[:3] + [three]], ['0.9', '4.0', '15.3', '25.5'])

    def test_roads(self):
        for a, rs in D['roads'].items():
            for w, n, b, mid, top, z, v in rs:
                self.assertTrue(w and n >= 3 and b <= n and mid <= top and v <= top and z >= '2023', (a, w))


if __name__ == '__main__':
    unittest.main()
