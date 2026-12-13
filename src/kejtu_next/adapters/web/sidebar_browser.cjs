// An ephemeral, user-driven page. No browser profile, desktop bridge or model tools.
'use strict';
const readline = require('node:readline');
const { chromium } = require(process.argv[2]);
const { input, capturePage } = require('./page_tools.cjs');
const line = message => process.stdout.write(JSON.stringify(message) + '\n');
const resources = new Map();
let browser, page, history, capture;
let serial = 0, local = '';

function allowed(url) {
  if (url.username || url.password || url.href.length > 2048) return false;
  if (local) return url.origin === local;
  return ['http:', 'https:'].includes(url.protocol) && !url.port;
}

async function start(command) {
  local = command.origin ? 'http://' + command.origin : '';
  const proxy = local ? { server: 'http://127.0.0.1:9', bypass: '<-loopback>' } :
    { server: 'http://127.0.0.1:' + command.port, username: 'kejtu', password: command.password, bypass: '<-loopback>' };
  browser = await chromium.launch({
    headless: true, chromiumSandbox: true, proxy,
    args: ['--disable-quic', '--disable-background-networking',
      '--force-webrtc-ip-handling-policy=disable_non_proxied_udp', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'],
  });
  const context = await browser.newContext({
    acceptDownloads: false, permissions: [], serviceWorkers: 'block', deviceScaleFactor: 1,
    viewport: { width: command.width, height: command.height },
    colorScheme: command.theme, reducedMotion: command.motion,
  });
  page = await context.newPage();
  page.setDefaultTimeout(4000);
  history = await context.newCDPSession(page);
  capture = capturePage(page, history);
  context.on('page', extra => { if (extra !== page) void extra.close().catch(() => {}); });
  page.on('dialog', dialog => dialog.dismiss().catch(() => {}));
  page.on('download', download => download.cancel().catch(() => {}));
  await context.routeWebSocket('**/*', socket => socket.close());
  await context.route('**/*', async route => {
    try {
      const req = route.request(), url = new URL(req.url());
      if (!allowed(url) || !['GET', 'HEAD'].includes(req.method()) ||
          (req.isNavigationRequest() && req.frame() !== page.mainFrame())) return await route.abort();
      // Public Chromium uses Kejtu's authenticated public-only proxy for every
      // hop. Local Chromium has an isolated network and no such proxy.
      if (!local) return await route.continue();
      if (resources.size >= 32) return await route.abort();
      const resource = ++serial;
      const result = await new Promise(resolve => {
        resources.set(resource, resolve);
        line({ resource, url: url.href });
      });
      if (result.data === undefined) return await route.abort();
      await route.fulfill({ status: result.status, contentType: result.mime,
        body: Buffer.from(result.data, 'base64') });
    } catch { await route.abort().catch(() => {}); }
  });
}

async function render(command) {
  const wait = { waitUntil: 'domcontentloaded', timeout: 10000 };
  if (command.action === 'open') await start(command);
  switch (command.action) {
    case 'open':
    case 'navigate': await page.goto(command.url, wait); break;
    case 'back': await page.goBack(wait); break;
    case 'forward': await page.goForward(wait); break;
    case 'reload': await page.reload(wait); break;
    default: await input(page, command);
  }
  return snapshot(command, false);
}

async function snapshot(command, retry) {
  const url = new URL(page.url());
  if (!allowed(url)) throw Error();
  const { currentIndex, entries } = await history.send('Page.getNavigationHistory');
  const frame = { ...page.viewportSize(), url: url.href,
    back: currentIndex > 0 && entries[currentIndex - 1].url !== 'about:blank',
    forward: currentIndex + 1 < entries.length };
  const rendered = await capture(frame, url, retry ? { capture: true } : command);
  // A click can commit a new page in the middle of taking the screenshot.
  if (!retry && page.url() !== url.href) return snapshot(command, true);
  return rendered;
}

const pipe = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
let pending = Promise.resolve();
pipe.on('line', raw => {
  const message = JSON.parse(raw);
  if ('resource' in message) {
    resources.get(message.resource)?.(message);
    resources.delete(message.resource);
  } else {
    pending = pending.then(async () => {
      try { line({ frame: await render(message) }); }
      catch { line({ error: true }); }
    });
  }
});
pipe.once('close', () => {
  for (const resolve of resources.values()) resolve({});
  void browser?.close();
});
