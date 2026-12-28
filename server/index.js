import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { handleApi } from './http/api.js';
import { RoomStore } from './infra/roomStore.js';

const serverDirectory = path.dirname(fileURLToPath(import.meta.url));
const projectDirectory = path.resolve(serverDirectory, '..');
const productionDirectory = path.join(projectDirectory, 'dist');
const roomStore = new RoomStore();
const port = Number(process.env.PORT || 3000);
const contentTypes = {
  '.css': 'text/css; charset=utf-8',
  '.html': 'text/html; charset=utf-8',
  '.ico': 'image/x-icon',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.webp': 'image/webp',
};

function serveFile(request, response, url) {
  const requestedPath = decodeURIComponent(url.pathname === '/' ? '/index.html' : url.pathname);
  const filePath = path.resolve(productionDirectory, `.${requestedPath}`);
  if (!filePath.startsWith(`${productionDirectory}${path.sep}`) && filePath !== path.join(productionDirectory, 'index.html')) {
    response.writeHead(403).end('Forbidden');
    return;
  }

  const resolvedPath = fs.existsSync(filePath) && fs.statSync(filePath).isFile()
    ? filePath
    : path.join(productionDirectory, 'index.html');
  if (!fs.existsSync(resolvedPath)) {
    response.writeHead(503, { 'content-type': 'text/plain; charset=utf-8' });
    response.end('Run npm run build before starting the production server.');
    return;
  }

  response.writeHead(200, {
    'content-type': contentTypes[path.extname(resolvedPath)] ?? 'application/octet-stream',
    'cache-control': resolvedPath.endsWith('.html') ? 'no-cache' : 'public, max-age=3600',
  });
  fs.createReadStream(resolvedPath).pipe(response);
}

const server = http.createServer(async (request, response) => {
  const url = new URL(request.url, `http://${request.headers.host || 'localhost'}`);
  const handled = await handleApi(request, response, url, roomStore);
  if (!handled) serveFile(request, response, url);
});

server.listen(port, '0.0.0.0', () => {
  console.log(`Holdem server running at http://localhost:${port}`);
});
