import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

root = pathlib.Path(__file__).parent
endpoint = 'http://127.0.0.1:49391'
identity = sys.argv[1]
token = ((root / 'data/auth-tokens/default').read_text().strip() if identity == 'root'
         else json.loads((root / f'{identity}-key.json').read_text())['token'])
headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json',
           'Accept': 'application/json, text/event-stream'}

def request(method, params, message_id=None):
    data = {'jsonrpc': '2.0', 'method': method, 'params': params}
    if message_id is not None:
        data['id'] = message_id
    req = urllib.request.Request(endpoint + '/mcp', json.dumps(data).encode(), headers)
    with urllib.request.urlopen(req, timeout=5) as reply:
        session_id = reply.headers.get('Mcp-Session-Id')
        if session_id:
            headers['Mcp-Session-Id'] = session_id
        for line in reply:
            if line.startswith(b'data:'):
                return json.loads(line[5:])
            if line.startswith(b'{'):
                return json.loads(line)
    return {}

init = request('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {},
                              'clientInfo': {'name': 'phase1a-probe', 'version': '1'}}, 1)
headers['MCP-Protocol-Version'] = init['result']['protocolVersion']
request('notifications/initialized', {})
started = time.perf_counter()
result = request('tools/call', {'name': sys.argv[2], 'arguments': json.loads(sys.argv[3])}, 2)
print(json.dumps({'ms': round((time.perf_counter() - started) * 1000, 1), 'result': result}))
