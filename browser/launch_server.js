// Starts a Playwright browser server for Camoufox using Playwright's public
// firefox.launchServer() API. Launch options arrive base64-encoded JSON on stdin
// (written by server.py), so secrets never show up in the process list.
//
// Run with the Node.js binary bundled in the playwright Python package and with
// that package's driver directory as the working directory.
const path = require('path');
const { firefox } = require(path.join(process.cwd(), 'package'));

function readStdin() {
  return new Promise((resolve, reject) => {
    let data = '';
    process.stdin.setEncoding('utf8');
    process.stdin.on('data', (chunk) => { data += chunk; });
    process.stdin.on('end', () => resolve(data));
    process.stdin.on('error', reject);
  });
}

(async () => {
  const options = JSON.parse(Buffer.from(await readStdin(), 'base64').toString());
  const server = await firefox.launchServer(options);
  // The endpoint path is the shared secret; log only host and port.
  const endpoint = new URL(server.wsEndpoint());
  console.log(`Playwright server listening on ${endpoint.host}`);

  const shutdown = async () => {
    await server.close().catch(() => {});
    process.exit(0);
  };
  process.on('SIGTERM', shutdown);
  process.on('SIGINT', shutdown);
  server.on('close', () => {
    console.error('Browser closed; exiting so the container restarts');
    process.exit(1);
  });
})().catch((err) => {
  console.error('Failed to launch server:', err && err.message ? err.message : err);
  process.exit(1);
});
