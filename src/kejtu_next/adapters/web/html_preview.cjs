// This process owns one private page. Only the host pipe can supply project files.
'use strict';
const { createHash } = require('node:crypto');
const readline = require('node:readline');
const { chromium } = require(process.argv[2]);

const origin = 'https://preview.invalid';
const policy = [
  "default-src 'none'", "script-src 'self' 'unsafe-inline'", "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:", "font-src 'self' data:", "media-src 'self' blob:",
  "connect-src 'self'", "frame-src 'none'", "object-src 'none'", "base-uri 'self'",
  "form-action 'none'", "worker-src 'none'", "sandbox allow-scripts allow-same-origin",
].join('; ');
const line = value => process.stdout.write(JSON.stringify(value) + '\n');

async function main() {
  const browser = await chromium.launch({
    headless: true, chromiumSandbox: true,
    ...(process.argv[3] ? { executablePath: process.argv[3] } : {}),
    // Even speculative requests and WebRTC have no direct network destination.
    proxy: { server: 'http://127.0.0.1:9', bypass: '<-loopback>' },
    args: ['--disable-quic', '--disable-background-networking',
      '--force-webrtc-ip-handling-policy=disable_non_proxied_udp', '--host-resolver-rules=MAP * ~NOTFOUND'],
  });
  const context = await browser.newContext({ offline: true, acceptDownloads: false, serviceWorkers: 'block',
    permissions: [], deviceScaleFactor: 1 });
  const page = await context.newPage();
  page.setDefaultTimeout(4000);
  context.on('page', extra => { if (extra !== page) void extra.close().catch(() => {}); });
  page.on('dialog', dialog => dialog.dismiss().catch(() => {}));
  page.on('download', download => download.cancel().catch(() => {}));
  await context.routeWebSocket('**/*', socket => socket.close());
  let id = 0;
  const resources = new Map();
  await context.route('**/*', async route => {
    try {
      const req = route.request(), url = new URL(req.url());
      if (url.origin !== origin || url.username || url.password || req.method() !== 'GET' ||
          req.frame() !== page.mainFrame() || resources.size >= 32) return await route.abort();
      const name = decodeURIComponent(url.pathname.slice(1));
      if (!name || name.length > 4096 || /[\x00-\x1f\\]/.test(name) ||
          name.split('/').some(part => !part || part === '.' || part === '..')) return await route.abort();
      const resource = ++id;
      const result = await new Promise(resolve => {
        resources.set(resource, resolve);
        line({ resource, path: name });
      });
      if (!result.data && result.data !== '') return await route.fulfill({ status: 404, body: '' });
      await route.fulfill({ status: 200, headers: { 'content-type': result.mime,
        'content-security-policy': policy, 'x-content-type-options': 'nosniff',
        'referrer-policy': 'no-referrer', 'cache-control': 'no-store' }, body: Buffer.from(result.data, 'base64') });
    } catch { await route.abort().catch(() => {}); }
  });
  let lastDigest = '';
  async function render(command) {
    switch (command.action) {
      case 'open':
        await page.setViewportSize({ width: command.width, height: command.height });
        await page.emulateMedia({ colorScheme: command.theme, reducedMotion: command.motion });
        await page.goto(origin + '/' + command.path.split('/').map(encodeURIComponent).join('/'),
          { waitUntil: 'load', timeout: 8000 });
        break;
      case 'resize':
        await page.setViewportSize({ width: command.width, height: command.height });
        await page.emulateMedia({ colorScheme: command.theme, reducedMotion: command.motion });
        break;
      case 'pointer':
        await page.mouse.move(command.x, command.y);
        if (command.phase === 'down') await page.mouse.down();
        if (command.phase === 'up') await page.mouse.up();
        break;
      case 'click':
        await page.mouse.click(command.x, command.y);
        break;
      case 'scroll':
        await page.mouse.move(command.x, command.y);
        await page.mouse.wheel(command.dx, command.dy);
        break;
      case 'key':
        await page.keyboard.press(command.key);
        break;
      case 'text':
        await page.keyboard.type(command.text);
        break;
      case 'frame': break;
      default: throw new Error('Unsupported preview input');
    }
    if (command.capture) {
      // Wheel input can finish before Chromium has painted the newly visible tiles.
      await page.waitForFunction(() => new Promise(done => {
        requestAnimationFrame(() => requestAnimationFrame(() => done(true)));
      }), undefined, { timeout: 1500 });
    }
    const url = new URL(page.url());
    if (url.origin !== origin) throw new Error('Open a page in this project to continue.');
    const frame = { ...page.viewportSize(), path: decodeURIComponent(url.pathname.slice(1)) };
    if (command.capture === false) return frame;
    // The displayed frame and the image offered to chat are the same bytes.
    let bytes = await page.screenshot({ type: 'png', scale: 'css', caret: 'initial', timeout: 4000 });
    let mime = 'image/png';
    if (bytes.length > 1400000) {
      mime = 'image/jpeg';
      bytes = await page.screenshot({ type: 'jpeg', quality: 65, scale: 'css', caret: 'initial', timeout: 4000 });
    }
    if (bytes.length > 1400000) throw new Error('Make the preview pane smaller and try again.');
    if (command.capture && page.url() !== url.href) throw new Error('The page navigated during capture.');
    const digest = createHash('sha256').update(bytes).digest('hex');
    if (command.capture || digest !== lastDigest) frame.image = 'data:' + mime + ';base64,' + bytes.toString('base64');
    lastDigest = digest;
    return frame;
  }
  const input = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  let work = Promise.resolve();
  input.on('line', raw => {
    const msg = JSON.parse(raw);
    if ('resource' in msg) {
      const resolve = resources.get(msg.resource);
      if (resolve) { resources.delete(msg.resource); resolve(msg); }
    } else {
      work = work.then(async () => {
        try { line({ frame: await render(msg) }); }
        catch { line({ error: 'The local page could not be rendered. Reload the preview to try again.' }); }
      });
    }
  });
  await new Promise(resolve => input.once('close', resolve));
  for (const resolve of resources.values()) resolve({});
  await browser.close();
}
main().catch(() => { process.exitCode = 1; });
