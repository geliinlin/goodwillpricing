const net = require('node:net');
const {assert,expect,fs,path,fixture,button,label,spawn,command} = require('./capture.cjs');

exports.desktop = async ({page,shot,pending,password,manifest,save}) => {
  if (!process.env.GW_DESKTOP_APP || process.platform !== 'darwin') {
    await pending(85,'A native macOS package was not supplied to this batch.');
    await pending(86,'A native macOS package was not supplied to this batch.');
    return;
  }
  await new Promise((resolve,reject) => {
    const listener = net.createServer();
    listener.once('error',reject);
    listener.listen(8501,'127.0.0.1',() => listener.close(resolve));
  });
  const version = (await command('sw_vers',['-productVersion'])).stdout.trim();
  const platform = 'macOS ' + version;
  const p = await page();
  let signin;
  const home = path.join(fixture,'desktop-profile');
  const browserScript = path.join(fixture,'record-browser-argument');
  const browserURL = path.join(fixture,'desktop-browser-url');
  await fs.mkdir(home);
  await fs.writeFile(browserScript, '#!/bin/sh\nprintf "%s\\n" "$1" > "$GW_CAPTURE_BROWSER_URL"\n',{mode:0o700});
  const executable = path.join(process.env.GW_DESKTOP_APP,'Contents/MacOS/GoodwillPricing');
  const env = {...process.env, HOME:home, BROWSER:browserScript, GW_CAPTURE_BROWSER_URL:browserURL};
  const native = spawn(executable,[],{env,detached:true,stdio:'ignore'});
  const exited = new Promise(resolve => {
    native.once('exit',resolve);
    native.once('error',resolve);
  });
  try {
    let url = '';
    for (let i = 0; i < 80; i++) {
      url = await fs.readFile(browserURL,'utf8').then(s => s.trim(),() => '');
      if (url || native.exitCode !== null) break;
      await new Promise(resolve => setTimeout(resolve,250));
    }
    assert.match(url,/^http:\/\/127\.0\.0\.1:\d+\/setup\/[\w-]+$/,'Native launcher did not open first-time setup.');
    await p.goto(url).catch(() => {throw new Error('Native first-run screen could not be opened.');});
    await expect(p.getByRole('heading',{name:/First-time Setup/})).toBeVisible();
    assert.equal(await p.locator('#password').getAttribute('type'),'password');
    assert.equal(await p.locator('#password').inputValue(),'');
    await shot(85,p,'Fresh native macOS app profile opened its real first-run setup wizard.',{
      streamlit:false, mask:[p.locator('#host,#port,#database,#user,#password,#ssl_ca')],
      details:{platform,redactions:'Connection form input values masked'},
    });
    const configText = await fs.readFile(path.join(fixture,'.streamlit/secrets.toml'),'utf8');
    const config = Object.fromEntries([...configText.matchAll(/^(\w+) = (.+)$/gm)]
      .map(([,key,value]) => [key,JSON.parse(value)]));
    for (const key of ['host','port','database','user','password']) {
      await p.locator('#'+key).fill(String(config[key]));
    }
    const submit = p.getByRole('button',{name:'Save & Open Goodwill'});
    await submit.click().catch(() => {throw new Error('Native setup form could not save connection settings.');});
    await expect(p.getByRole('heading',{name:'Connection settings saved on this computer.'})).toBeVisible();
    const base = 'http://127.0.0.1:8501';
    for (let i = 0; i < 120; i++) {
      const ready = await fetch(base + '/_stcore/health').then(result => result.ok,() => false);
      if (ready) break;
      if (native.exitCode !== null) throw new Error('Native package exited before the app became healthy.');
      await new Promise(resolve => setTimeout(resolve,250));
    }
    signin = await page();
    await signin.goto(base);
    await expect(button(signin,'Login')).toBeVisible();
    const dismiss = signin.getByText("Don't show again",{exact:true});
    if (await dismiss.isVisible()) {
      await dismiss.click();
      await expect(signin.getByText('Help agents write better apps',{exact:true})).toBeHidden();
    }
    await shot(86,signin,'The current native macOS package launched its own Streamlit sign-in screen.',{
      details:{platform},
    });
    // Sign-in on this screen is outside SS-086. Record the additional probe
    // separately so a packaged connection issue cannot invalidate launch evidence.
    await label(signin,'Email or Username').fill('admin_e2e');
    await label(signin,'Password').fill(password);
    await button(signin,'Login').click();
    try {
      await expect(button(signin,'Logout')).toBeVisible();
      manifest.native_follow_up_login = 'Passed against the disposable database.';
      await save();
      console.log('Native follow-up login passed.');
    } catch {
      const connectionError = await signin.getByText('Cannot connect to the database.',{exact:false}).count();
      manifest.native_follow_up_login = 'The follow-up packaged sign-in did not reach the dashboard.' +
        (connectionError ? ' The packaged UI reported a database connection error.' : '');
      await save();
      console.log(manifest.native_follow_up_login);
    }
  } finally {
    await signin?.close();
    await p.close();
    if (native.pid) {
      try { process.kill(-native.pid,'SIGTERM'); } catch (error) { if (error.code !== 'ESRCH') throw error; }
      await exited;
    }
  }
};
