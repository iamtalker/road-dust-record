"""공공데이터포털에서 도로 재비산먼지 측정 정보(15021888)의 달마다 파일을 work/months/에 받는다. 가입이 필요 없다."""
import concurrent.futures as cf
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).parent / 'work' / 'months'
S, PID = 'https://www.data.go.kr', '15021888'


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0', 'Referer': S + '/'}), timeout=60).read()


def save(pk):
    try:
        j = json.loads(get(f'{S}/tcs/dss/selectFileDataDownload.do?' + urllib.parse.urlencode({'publicDataPk': PID, 'publicDataDetailPk': pk})))
        name = j['dataSetFileDetailInfo']['dataNm']
        q = {'atchFileId': j['atchFileId'], 'fileDetailSn': j['fileDetailSn'], 'dataNm': name}
        f = OUT / (re.search(r'(\d{8})', name)[1] + '_' + pk[-6:] + '.raw')
        f.write_bytes(get(f'{S}/cmm/cmm/fileDownload.do?' + urllib.parse.urlencode(q)))
        return f.name
    except Exception as e:
        return f'{pk} {e!r}'[:120]


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    keys = {re.search(r'publicDataDetailPk" value="([^"]+)', get(f'{S}/data/{PID}/fileData.do').decode('utf-8', 'ignore'))[1]}
    keys |= {k.split('/')[-1] for k in json.loads(get(f'https://infuser.odcloud.kr/oas/docs?namespace={PID}/v1'))['paths']}
    with cf.ThreadPoolExecutor(4) as ex:
        got = list(ex.map(save, sorted(keys)))
    print(len(keys), '받음', sum(g.endswith('.raw') for g in got), [g for g in got if not g.endswith('.raw')])
