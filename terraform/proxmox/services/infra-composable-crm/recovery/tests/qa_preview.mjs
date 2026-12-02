import { createServer } from 'node:https';
import { readFile, stat } from 'node:fs/promises';
import { resolve, extname, sep } from 'node:path';

const [web, cert, key] = process.argv.slice(2);
const root = resolve(web);
const contentType = {
  '.html':'text/html', '.js':'application/javascript', '.css':'text/css',
  '.png':'image/png', '.jpg':'image/jpeg', '.svg':'image/svg+xml', '.webp':'image/webp',
};
createServer({ cert:await readFile(cert), key:await readFile(key) }, async (request, response) => {
  try {
    const { pathname } = new URL(request.url, 'https://qa-local.example.test:8443');
    if (request.method !== 'GET' || pathname.startsWith('/api/')) {
      response.writeHead(404).end();
      return;
    }
    const target = resolve(root, '.' + pathname);
    if (!target.startsWith(root + sep) && target !== root) {
      response.writeHead(404).end();
      return;
    }
    const file = (await stat(target).catch(() => null))?.isFile() ? target : resolve(root, 'index.html');
    response.setHeader('content-type', contentType[extname(file)] ?? 'application/octet-stream');
    response.end(await readFile(file));
  } catch {
    response.writeHead(500).end();
  }
}).listen(8443, '127.0.0.1');
