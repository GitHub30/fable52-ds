// Local preview of dist/ under the same path as GitHub Pages.
//
//   node web/serve.mjs [port]     ->  http://localhost:8080/fable52-ds/

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const dist = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'dist');
const port = Number(process.argv[2] || process.env.PORT || 8080);
const base = new URL(process.env.SITE_URL || 'https://github30.github.io/fable52-ds/').pathname.replace(/\/*$/, '/');

const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.webmanifest': 'application/manifest+json; charset=utf-8',
  '.wasm': 'application/wasm',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.webp': 'image/webp',
  '.txt': 'text/plain; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
};
const COMPRESSIBLE = /^(text\/|application\/(json|manifest\+json|wasm|xml)|image\/svg)/;

function send(req, res, status, file) {
  const type = TYPES[path.extname(file)] || 'application/octet-stream';
  let body = fs.readFileSync(file);
  const headers = { 'content-type': type, 'cache-control': 'max-age=600', vary: 'accept-encoding' };
  if (COMPRESSIBLE.test(type) && /\bgzip\b/.test(String(req.headers['accept-encoding'] || ''))) {
    body = zlib.gzipSync(body);
    headers['content-encoding'] = 'gzip';
  }
  headers['content-length'] = body.length;
  res.writeHead(status, headers);
  res.end(req.method === 'HEAD' ? undefined : body);
}

http
  .createServer((req, res) => {
    const url = new URL(req.url, 'http://localhost');
    let p;
    try {
      p = decodeURIComponent(url.pathname);
    } catch {
      p = '/';
    }
    if (p === '/') {
      res.writeHead(302, { location: base });
      res.end();
      return;
    }
    const notFound = () => {
      const page = path.join(dist, '404.html');
      if (fs.existsSync(page)) send(req, res, 404, page);
      else {
        res.writeHead(404);
        res.end('not found');
      }
    };
    if (!p.startsWith(base)) return notFound();
    let file = path.join(dist, p.slice(base.length));
    if (!file.startsWith(dist)) return notFound();
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) {
      if (!p.endsWith('/')) {
        res.writeHead(301, { location: `${p}/${url.search}` });
        res.end();
        return;
      }
      file = path.join(file, 'index.html');
    }
    if (!fs.existsSync(file)) return notFound();
    send(req, res, 200, file);
  })
  .listen(port, () => console.log(`http://localhost:${port}${base}`));
