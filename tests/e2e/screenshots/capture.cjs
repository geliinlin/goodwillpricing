const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const {createWriteStream} = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {spawn, execFile} = require('node:child_process');
const {promisify} = require('node:util');
const expect = locator => ({
  toBeVisible: () => locator.waitFor({state:'visible'}),
  toBeHidden: () => locator.waitFor({state:'hidden'}),
  toHaveCount: async n => assert.equal(await locator.count(), n),
  toBeDisabled: async () => controlState(locator, true),
  toBeEnabled: async () => controlState(locator, false),
  toHaveValue: async value => assert.equal(await locator.inputValue(), value),
});
async function controlState(locator, disabled) {
  for (let attempt = 0; attempt < 30; attempt++) {
    if (await locator.isDisabled() === disabled) return;
    await new Promise(resolve => setTimeout(resolve,100));
  }
  throw new Error('Expected ' + (disabled ? 'disabled ' : 'enabled ') + locator);
}
const {startApp} = require('../browser_fixture.cjs');

const output = process.env.GW_SCREENSHOTS;
const fixture = process.env.GW_E2E_DIR;
const id = n => 'SS-' + String(n).padStart(3, '0');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const command = promisify(execFile);
const button = (p, name) => p.getByRole('button', {name, exact: typeof name === 'string'});
const text = (p, name) => p.getByText(name, {exact: typeof name === 'string'});
const label = (p, name) => p.getByLabel(name, {exact: true});
const combo = (p, name) => p.getByRole('combobox', {name, exact: true});
const widget = (p, key) => p.locator('.st-key-' + key);
const alert = p => p.locator('[data-testid="stAlert"]');

async function idle(scope) {
  const p = typeof scope.page === 'function' ? scope.page() : scope;
  await new Promise(resolve => setTimeout(resolve,150));
  await p.locator('[data-testid="stApp"][data-test-script-state="notRunning"]').waitFor();
  await p.locator('[data-stale="true"]').first().waitFor({state: 'detached'});
}
async function click(p, name) {
  await button(p, name).click();
  await idle(p);
}
async function enter(p, name, value) {
  const field = label(p, name);
  await field.fill(value);
  await field.press('Enter');
  await idle(p);
}
async function choose(p, name, value, scope = p) {
  const input = combo(scope, name);
  await input.click();
  await input.fill(typeof value === 'string' ? value : '');
  await p.getByRole('option', {name: value, exact: typeof value === 'string'}).click();
  await idle(p);
}
async function row(p, index = 0, scope = p) {
  await scope.locator('[data-testid="stDataFrame"] .dvn-scroller').first()
    .click({position:{x: 16, y: 55 + 35 * index}});
}

async function main() {
  const manifestFile = path.join(output, 'manifest.json');
  const manifest = JSON.parse(await fs.readFile(manifestFile, 'utf8'));
  const cleanup = [];
  const log = createWriteStream(path.join(fixture,'app.log'));
  const only = process.argv.slice(2);
  async function save() {
    await fs.writeFile(manifestFile + '.new', JSON.stringify(manifest, null, 2) + '\n');
    await fs.rename(manifestFile + '.new', manifestFile);
  }
  async function completed(task) {
    if (task.status !== 'captured') return false;
    try { return sha(await fs.readFile(path.join(output, task.filename))) === task.sha256; }
    catch { return false; }
  }
  try {
    const {base, browser, password} = await startApp({after: fn => cleanup.unshift(fn)}, {recoveryBase: true, appLog: log});
    const {width, height, device_scale_factor: deviceScaleFactor} = manifest.viewport;
    async function page() {
      const p = await browser.newPage({viewport:{width,height}, deviceScaleFactor, acceptDownloads:true});
      p.setDefaultTimeout(6500);
      return p;
    }
    async function shot(n, p, validation, options = {}) {
      const task = manifest.tasks[id(n)];
      if (await completed(task)) return;
      if (options.streamlit !== false) {
        await idle(p);
        await expect(p.locator('[data-testid="stException"]')).toHaveCount(0);
        if (!options.keepScroll) {
          await p.locator('[data-testid="stMain"]').evaluate(e => {e.scrollTop = 0;});
        }
      }
      const bytes = await p.screenshot({animations:'disabled', caret:'hide', mask:options.mask || [], maskColor:'#45586a'});
      const file = path.join(output, task.filename);
      await fs.writeFile(file + '.new', bytes);
      await fs.rename(file + '.new', file);
      Object.assign(task, {status:'captured', sha256:sha(bytes), validation,
        captured_at:new Date().toISOString(), ...(options.details || {})});
      delete task.reason;
      delete task.application_limitation;
      await save();
      console.log(id(n), validation);
    }
    async function pending(n, reason, applicationLimitation = false) {
      const task = manifest.tasks[id(n)];
      if (await completed(task)) return;
      Object.assign(task, {status:'pending', reason, application_limitation:applicationLimitation});
      await save();
    }
    async function signIn(p, username, secret = password, open = true) {
      if (open) await p.goto(base);
      await label(p, 'Email or Username').fill(username);
      await label(p, 'Password').fill(secret);
      await click(p, 'Login');
    }
    async function login(p, username) {
      await signIn(p, username);
      await expect(button(p,'Logout')).toBeVisible();
    }
    async function pdf(n, p, name, filename, verify) {
      const task = manifest.tasks[id(n)];
      if (await completed(task)) return;
      const downloads = path.join(output, 'pdf');
      await fs.mkdir(downloads, {recursive:true});
      const pending = p.waitForEvent('download');
      await text(p, name).click();
      const download = await pending;
      const file = path.join(downloads, filename);
      await download.saveAs(file);
      const bytes = await fs.readFile(file);
      assert.equal(bytes.subarray(0,5).toString(), '%PDF-');
      const png = path.join(fixture, id(n) + '-render.png');
      const {stdout} = await command(process.env.GW_DOC_PYTHON || 'python3',
        [path.join(__dirname,'render_pdf.py'),file,png],{timeout:15000});
      const verified = verify(stdout, bytes);
      const raster = await fs.readFile(png);
      const viewer = await page();
      try {
        await viewer.goto('data:image/png;base64,' + raster.toString('base64'));
        await shot(n,viewer,verified,{streamlit:false,details:{pdf:'pdf/'+filename,pdf_sha256:sha(bytes), page_image_sha256:sha(raster)}});
      } finally { await viewer.close(); }
    }
    const ctx = {base,browser,password,page,shot,pending,signIn,login,pdf,manifest,save};
    const {captureRecommendation, ...pricing} = require('./pricing.cjs');
    if (only.length === 1 && only[0] === 'SS-056') {
      if (!(await completed(manifest.tasks['SS-056']))) await captureRecommendation(ctx);
      return;
    }
    const groups = {...require('./accounts.cjs'), ...require('./administration.cjs'),
      ...pricing, ...require('./delivery.cjs')};
    for (const [module, run] of Object.entries(groups)) {
      if (only.length && !only.includes(module)) continue;
      const entries = Object.entries(manifest.tasks).filter(([, task]) => task.module === module);
      if (!entries.length) continue;
      if ((await Promise.all(entries.map(([,task]) => task.application_limitation || completed(task)))).every(Boolean)) continue;
      console.log('Module', module);
      try { await run(ctx); }
      catch (error) {
        // Playwright errors can include recovery URLs and submitted field values.
        const safe = (error.stack || String(error))
          .replace(/(reset_token=|\/setup\/)[A-Za-z0-9_-]+/g,'$1[redacted]')
          .replaceAll(password,'[redacted]')
          .replace(/DemoCapture-[A-Za-z0-9!-]+/g,'[redacted]');
        console.error(safe);
        const source = safe.split('\n').find(line => /screenshots\/(accounts|administration|pricing|delivery)\.cjs:\d+/.test(line));
        const reason = 'Scenario or prerequisite failed at ' + (source?.trim().replace(process.cwd()+'/', '') || 'module setup') + '.';
        for (const [key, task] of entries) {
          if (!(await completed(task)) && !task.application_limitation) {
            await pending(Number(key.slice(3)), reason);
          }
        }
      }
    }
  } finally {
    for (const close of cleanup) await close();
    log.end();
  }
}

module.exports = {assert,expect,fs,path,fixture,output,button,text,label,combo,widget,alert,idle,click,enter,choose,row,sha,command,spawn};
if (require.main === module) main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
