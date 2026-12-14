"""CT630: imagen PNG sintética sin pistas de color en el prompt."""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import sys
import time
import urllib.request
import zlib

MODEL = 'gemma-4-e4b'
ENDPOINTS = {'direct': '127.0.0.1:8080', 'maintenance': '127.0.0.1:8081',
             'shared': '192.168.1.67:8080'}
GROUP = Path('/sys/fs/cgroup/system.slice/llama-server.service')


def chunk(tag, data):
    return (struct.pack('>I', len(data)) + tag + data
            + struct.pack('>I', zlib.crc32(tag + data)))


def image():
    header = struct.pack('>IIBBBBB', 256, 256, 8, 2, 0, 0, 0)
    row = b'\0' + bytes([255, 0, 0]) * 128 + bytes([0, 0, 255]) * 128
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
           + chunk(b'IDAT', zlib.compress(row * 256)) + chunk(b'IEND', b''))
    return 'data:image/png;base64,' + base64.b64encode(png).decode()


def api(path, body=None):
    key = Path('/etc/llama/api.key').read_text().strip()
    req = urllib.request.Request('http://' + ENDPOINTS[sys.argv[1]] + path,
                                 json.dumps(body).encode() if body else None,
                                 {'Authorization': 'Bearer ' + key,
                                  'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=300) as response:
        return json.load(response)


def rss():
    return sum(int(line.split()[1]) for pid in (GROUP/'cgroup.procs').read_text().split()
               for line in Path('/proc', pid, 'status').read_text().splitlines()
               if line.startswith('VmRSS:'))


def main():
    for attempt in range(60):
        try:
            props = api('/props?model=' + MODEL)
            break
        except OSError:
            if attempt == 59:
                raise
            time.sleep(2)
    print(json.dumps(props.get('modalities')), flush=True)
    if props['modalities']['vision'] is not True:
        raise ValueError('Visión inactiva')
    content = [{'type': 'image_url', 'image_url': {'url': image()}},
               {'type': 'text', 'text': 'Name the two colors from left to right. '
                                        'Reply with only two English words.'}]
    body = dict(model=MODEL, messages=[dict(role='user', content=content)],
                temperature=0, max_tokens=24, cache_prompt=False, stream=False)
    peak = rss()
    with ThreadPoolExecutor(1) as pool:
        start = time.monotonic()
        job = pool.submit(api, '/v1/chat/completions', body)
        while not job.done():
            peak = max(peak, rss())
            try:
                job.result(timeout=0.1)
            except TimeoutError:
                pass
        result = job.result()
        elapsed = time.monotonic() - start
    answer = result['choices'][0]['message']['content'].strip()
    print(json.dumps(dict(answer=answer, seconds=round(elapsed, 3),
                          peak_rss_kib=max(peak, rss()), usage=result.get('usage'))))
    if answer.lower().replace(',', ' ').strip('.').split() != ['red', 'blue']:
        raise ValueError('Orden de colores incorrecto')


if __name__ == '__main__':
    main()
