"""CT630. Medición del servicio completo a intervalos de 100 ms."""
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

group = Path('/sys/fs/cgroup/system.slice/llama-server.service')
key = Path('/etc/llama/api.key').read_text().strip()
model = 'gemma-4-e4b'


def chat(prompt, limit):
    body = dict(model=model, messages=[dict(role='user', content=prompt)],
                max_tokens=limit, temperature=0, cache_prompt=False, stream=False)
    req = urllib.request.Request('http://127.0.0.1:8080/v1/chat/completions',
                                 json.dumps(body).encode(), {
                                     'Authorization': 'Bearer ' + key,
                                     'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=240) as response:
        result = json.load(response)
    if not result['choices'][0]['message']['content'].strip():
        raise ValueError('Respuesta vacía')
    return result['timings']


def cpu():
    return int((group/'cpu.stat').read_text().split()[1])


def rss():
    return sum(int(line.split()[1]) for pid in (group/'cgroup.procs').read_text().split()
               for line in Path('/proc', pid, 'status').read_text().splitlines()
               if line.startswith('VmRSS:'))


time.sleep(3)
chat('Responde solo OK.', 16)
if not any('/root/models/gemma-4-E4B-it-UD-Q4_K_XL.gguf' in
           Path('/proc', pid, 'maps').read_text()
           for pid in (group/'cgroup.procs').read_text().split()):
    raise ValueError('GGUF incorrecto')
prompt = 'Enumera en español cien usos de la energía solar y explica cada uno. ' + (
    'Incluye ejemplos agrícolas, domésticos e industriales. ' * 32)
with ThreadPoolExecutor(1) as pool:
    start, initial = time.monotonic(), cpu()
    job = pool.submit(chat, prompt, 128)
    samples = []
    while True:
        samples.append(rss())
        if job.done():
            break
        time.sleep(0.1)
    elapsed = time.monotonic() - start
    usage = (cpu() - initial) / 10000 / elapsed
    print(json.dumps(dict(model=model, timings=job.result(), seconds=elapsed,
                          cpu_percent=usage, peak_rss_kib=max(samples), samples=len(samples))))
