#!/usr/bin/env node
const { chromium } = require('playwright');
const path = require('path');

function fileUrl(filePath) {
  const absolute = path.resolve(filePath).replace(/\\/g, '/');
  return 'file:///' + absolute.split('/').map((part, index) => index < 3 ? part : encodeURIComponent(part)).join('/');
}

(async () => {
  const htmlPath = process.argv[2];
  const screenshotDir = process.argv[3] || path.dirname(path.resolve(htmlPath));
  if (!htmlPath) throw new Error('Usage: browser_check.js <article.html> [screenshot-dir]');

  const browser = await chromium.launch({ headless: true });
  const errors = [];
  const desktop = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  desktop.on('console', msg => { if (msg.type() === 'error') errors.push('console: ' + msg.text()); });
  desktop.on('pageerror', error => errors.push('pageerror: ' + error.message));
  await desktop.goto(fileUrl(htmlPath), { waitUntil: 'load', timeout: 60000 });
  await desktop.waitForTimeout(600);
  const desktopStats = await desktop.evaluate(() => {
    const article = document.querySelector('#wechatArticle, #wechat-article');
    const images = [...article.querySelectorAll('img')];
    selectArticle();
    const selectedLength = getSelection().toString().length;
    getSelection().removeAllRanges();
    return {
      articleTextLength: article?.innerText.length || 0,
      selectedLength,
      imageCount: images.length,
      imagesLoaded: images.every(image => image.complete && image.naturalWidth > 0),
      buttons: document.querySelectorAll('.toolbar button').length,
      scrollHeight: document.documentElement.scrollHeight,
    };
  });
  await desktop.screenshot({ path: path.join(screenshotDir, 'wechat-desktop-top.png') });
  await desktop.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  await desktop.waitForTimeout(200);
  await desktop.screenshot({ path: path.join(screenshotDir, 'wechat-desktop-bottom.png') });

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
  mobile.on('console', msg => { if (msg.type() === 'error') errors.push('mobile console: ' + msg.text()); });
  mobile.on('pageerror', error => errors.push('mobile pageerror: ' + error.message));
  await mobile.goto(fileUrl(htmlPath), { waitUntil: 'load', timeout: 60000 });
  await mobile.waitForTimeout(400);
  const mobileStats = await mobile.evaluate(() => ({
    bodyScrollWidth: document.body.scrollWidth,
    viewportWidth: window.innerWidth,
    articleWidth: Math.round(document.querySelector('#wechatArticle, #wechat-article')?.getBoundingClientRect().width || 0),
  }));
  await mobile.screenshot({ path: path.join(screenshotDir, 'wechat-mobile-top.png') });
  await browser.close();

  if (!desktopStats.imagesLoaded) errors.push('One or more images failed to load');
  if (desktopStats.buttons !== 5) errors.push(`Expected 5 toolbar buttons, found ${desktopStats.buttons}`);
  if (Math.abs(desktopStats.articleTextLength - desktopStats.selectedLength) > 20) errors.push('Article selection length does not match visible text');
  if (mobileStats.bodyScrollWidth > mobileStats.viewportWidth) errors.push(`Mobile horizontal overflow: ${mobileStats.bodyScrollWidth} > ${mobileStats.viewportWidth}`);
  const result = { desktopStats, mobileStats, errors, passed: errors.length === 0 };
  console.log(JSON.stringify(result, null, 2));
  process.exit(result.passed ? 0 : 1);
})().catch(error => { console.error(error); process.exit(1); });
