"""Run with python test_api.py [base URL]. Uses disposable accounts."""
import sys
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

base = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:8787'


def call(method, path, key='', body=None, expected=200):
    data = json.dumps(body).encode() if body is not None else None
    headers = {'User-Agent':'PocketTrackTests/1.0', 'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'}
    try:
        response = urlopen(Request(base + '/api/' + path, data, headers, method=method), timeout=30)
    except HTTPError as exc:
        response = exc
    assert response.status == expected, (method, path, response.status, response.read()[:180])
    return json.load(response)


if __name__ == '__main__':
    assert call('GET', 'health')['status'] == 'ok'
    a = call('POST', 'accounts', expected=201)['key']
    b = call('POST', 'accounts', expected=201)['key']
    assert a != b
    month = 'expenses?month=2026-12'
    call('GET', month, expected=401)
    call('GET', 'expenses?month=2026-13', a, expected=400)
    call('GET', 'expenses?month=2026-14', a, expected=400)
    row = dict(title="Joe's lunch", category='Food', day='2026-12-24', cents=1250)
    for invalid in [dict(cents=-1), dict(cents=1.2), dict(day='2026-02-30'), dict(title=' '), dict(category='Bad')]:
        call('POST', 'expenses', a, row | invalid, 400)
    path = 'expenses/' + str(call('POST', 'expenses', a, row, 201)['id'])
    assert not call('GET', month, b)['items']
    call('DELETE', path, b, expected=404)
    call('PUT', path, b, row, 404)
    call('PUT', path, a, row | dict(cents=995))
    second = 'expenses/' + str(call('POST', 'expenses', a, row, 201)['id'])
    for amount in (1000, 5000):
        call('PUT', 'budget', a, dict(month='2026-12', cents=amount))
    report = call('GET', month, a)
    assert report['totals'] == [{'category':'Food','total':2245}]
    assert report['budget'] == 5000 and not call('GET', month, b)['budget']
    assert not call('GET', 'expenses?month=2027-01', a)['items']
    call('DELETE', path, a)
    call('DELETE', second, a)
    assert not call('GET', month, a)['items']
    print('PASS: authentication, validation, isolation, CRUD, month, budget and SQL totals')

