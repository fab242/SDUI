/* Lokale Dashboard-Brücke: statische Dashboard-Routen erhalten die Basic-
 * Anmeldung; API-Aufrufe bleiben unverändert und benötigen X-Api-Key. */
const http = require('http');

const basic = `Basic ${Buffer.from(
  `${process.env.WAHA_DASHBOARD_USERNAME}:${process.env.WAHA_DASHBOARD_PASSWORD}`,
).toString('base64')}`;

const server = http.createServer((request, response) => {
  let path = request.url || '/';
  if (path === '/') {
    response.writeHead(302, { Location: '/dashboard/' });
    response.end();
    return;
  }

  const headers = { ...request.headers, host: '127.0.0.1:3000' };
  // Nur Dashboard-Dateien benötigen den Basic-Zugang. Für /api bleibt der
  // X-Api-Key des Dashboards bzw. der SDUI-Apps maßgeblich.
  if (path.startsWith('/dashboard')) {
    headers.authorization = basic;
  }

  const upstream = http.request({
    hostname: '127.0.0.1',
    port: 3000,
    path,
    method: request.method,
    headers,
  }, (upstreamResponse) => {
    response.writeHead(upstreamResponse.statusCode || 502, upstreamResponse.headers);
    upstreamResponse.pipe(response);
  });
  upstream.on('error', (error) => {
    response.writeHead(502, { 'Content-Type': 'text/plain; charset=utf-8' });
    response.end(`WAHA Dashboard noch nicht bereit: ${error.message}`);
  });
  request.pipe(upstream);
});

server.listen(3001, '0.0.0.0', () => {
  console.log('Dashboard-Brücke gestartet auf Port 3001.');
});
