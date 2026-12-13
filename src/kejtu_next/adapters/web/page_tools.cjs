// Page input and displayed pixels only. Session owners validate the origin and authorize resources.
'use strict';
const { createHash } = require('node:crypto');

async function input(page, command) {
  switch (command.action) {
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
}

function capturePage(page, session) {
  let lastDigest = '';
  let lastPointerFrame = -Infinity;
  let quickFrames = true;
  async function viewport() {
    session ??= await page.context().newCDPSession(page);
    const { data } = await session.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true });
    return Buffer.from(data, 'base64');
  }
  return async function capture(frame, url, command) {
    if (command.capture === false) return frame;
    // Let a quick press reach release without an intervening PNG encode.
    // The desktop requests a settled frame for a hover or a held press.
    if (command.action === 'pointer' && command.phase !== 'up' && !command.capture) {
      if (command.phase === 'down' || performance.now() - lastPointerFrame < 65) return frame;
      lastPointerFrame = performance.now();
    }
    // A raw viewport capture can stall across a navigation. Use it only
    // during bursts, then fall back to Playwright without replaying input.
    let bytes;
    if (quickFrames && !command.capture && ['scroll', 'text', 'resize'].includes(command.action)) {
      let timeout;
      try {
        bytes = await Promise.race([
          viewport(),
          new Promise(resolve => { timeout = setTimeout(resolve, 350); }),
        ]);
      } catch {
        // A closed page or unavailable CDP session is handled by the bounded capture below.
      } finally {
        clearTimeout(timeout);
      }
      if (!bytes) quickFrames = false;
    }
    if (!bytes || bytes.length > 1400000) {
      bytes = await page.screenshot({ type: 'png', scale: 'css', caret: 'initial', timeout: 4000 });
    }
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
}

module.exports = { input, capturePage };
