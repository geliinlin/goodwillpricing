const {assert,expect,fs,path,fixture,button,text,label,combo,alert,idle,click,enter,choose,row} = require('./capture.cjs');

const denied = /Invalid email, username or password, or account is unavailable/;

exports.authentication = async ctx => {
  const {base,page,shot,signIn,login} = ctx;
  const p = await page();
  try {
    await p.goto(base);
    await expect(label(p,'Email or Username')).toBeVisible();
    assert.equal(await label(p,'Password').getAttribute('type'), 'password');
    await expect(button(p,'Forgot Password?')).toBeVisible();
    await shot(1,p,'Signed-out form shows the identifier, masked password and recovery entry point.');
    await click(p,'Login');
    await expect(text(p,denied)).toBeVisible();
    await shot(2,p,'Blank credentials were rejected with the application’s generic login error.');
    await signIn(p,'staff_e2e','invalid-fixture-password',false);
    await expect(text(p,denied)).toBeVisible();
    await expect(button(p,'Logout')).toBeHidden();
    await shot(3,p,'Wrong password was rejected and no authenticated navigation was available.');
    await signIn(p,'inactive_e2e',undefined,false);
    await expect(text(p,denied)).toBeVisible();
    await shot(4,p,'Correct credentials for the inactive fixture user triggered the sign-in denial.');
    await click(p,'Forgot Password?');
    await label(p,'Email').fill('other_e2e@example.invalid');
    await button(p,'Send Reset Link').click();
    await text(p,/If an active account uses that email/).waitFor({timeout:20000});
    await expect(text(p,/If an active account uses that email/)).toBeVisible();
    const token = await fs.readFile(path.join(fixture,'mail/other_e2e@example.invalid'),'utf8');
    await shot(5,p,'Recovery response shown and the reset link reached the isolated SMTP catcher.');
    await p.goto(base + '/?reset_token=' + encodeURIComponent(token));
    const newPassword = 'DemoCapture-Reset-74!';
    const setPasswords = async confirm => {
      await label(p,'New Password').fill(newPassword);
      await label(p,'Confirm New Password').fill(confirm);
    };
    for (const name of ['New Password','Confirm New Password']) {
      assert.equal(await label(p,name).getAttribute('type'),'password');
    }
    await setPasswords('DemoCapture-Mismatch-75!');
    await shot(6,p,'A valid link from the test mailbox opened the form with two masked password fields.');
    await click(p,'Save New Password');
    await expect(text(p,'Passwords do not match.')).toBeVisible();
    await shot(7,p,'Submitting different masked passwords displayed the mismatch error.');
    await setPasswords(newPassword);
    await click(p,'Save New Password');
    await expect(text(p,'Password updated. Please sign in with your new password.')).toBeVisible();
    assert.equal(new URL(p.url()).search,'');
    ctx.otherPassword = newPassword;
    await shot(8,p,'Valid reset returned to sign-in and displayed a successful password update.');
    await signIn(p,'other_e2e',newPassword,false);
    await expect(button(p,'Logout')).toBeVisible();
    await signIn(p,'first_e2e');
    await expect(p.getByRole('heading',{name:'Change Your Temporary Password'})).toBeVisible();
    await shot(9,p,'The first-sign-in account was prompted to change its temporary password.');
    await login(p,'staff_e2e');
    await click(p,'Logout');
    await expect(button(p,'Login')).toBeVisible();
    await expect(button(p,'Logout')).toBeHidden();
    await shot(10,p,'Staff logout returned to the signed-out form and removed authenticated navigation.');
  } finally { await p.close(); }
};

exports.dashboards = async ({page,shot,login}) => {
  const p = await page();
  try {
    await login(p,'admin_e2e');
    await expect(button(p,'Configuration')).toBeVisible();
    await expect(button(p,/Open Pricing History/)).toBeVisible();
    await shot(11,p,'Management-enabled administrator dashboard showed privileged navigation and quick actions.');
    await login(p,'limited_e2e');
    await expect(button(p,'Users')).toBeHidden();
    await expect(button(p,'Configuration')).toBeHidden();
    await expect(button(p,'Reports')).toBeVisible();
    await shot(12,p,'Administrator without the grant retained Reports access and had no Users or Configuration actions.');
    await login(p,'staff_e2e');
    await expect(text(p,/Test North/).first()).toBeVisible();
    await expect(button(p,/Start Pricing/)).toBeVisible();
    await shot(13,p,'Staff dashboard showed the assigned demonstration branch and pricing action.');
  } finally { await p.close(); }
};

exports.users = async ({page,shot,login}) => {
  const p = await page();
  try {
    const search = async term => {
      const input = combo(p,'Search users');
      await input.fill(term);
      await input.press('Enter');
      await idle(p);
    };
    const filtered = async term => {
      await search(term);
      await expect(text(p,/1 of \d+ accounts shown/)).toBeVisible();
      await row(p);
      await expect(button(p,'Edit User Profile')).toBeVisible();
    };
    const add = () => click(p,'+ Add New User');
    const fields = async (username, email) => {
      for (const [name,value] of [['First Name','Casey'],['Last Name','Demo'],['Username',username],['Email address',email]]) {
        await enter(p,name,value);
      }
      await choose(p,'Branch','Test South');
    };
    await login(p,'admin_e2e');
    await click(p,'Users');
    await expect(button(p,'+ Add New User')).toBeVisible();
    await expect(p.locator('.gw-users-metrics-grid > *')).toHaveCount(5);
    await shot(14,p,'User Management displayed five summary cards, filters and the user directory.');
    await search('staff_e2e');
    await choose(p,'Role','Store Staff');
    await choose(p,'Status','Active');
    await expect(text(p,/1 of \d+ accounts shown/)).toBeVisible();
    await shot(15,p,'Search term, role and status filters narrowed the directory to one account.');
    await row(p);
    await expect(button(p,'Edit User Profile')).toBeVisible();
    await expect(button(p,'Send Password Reset Email')).toBeVisible();
    await shot(16,p,'Selected staff account showed role, branch, profile, status and recovery controls.');
    await expect(button(p,'Save status')).toBeDisabled();
    await shot(17,p,'Save status was disabled for the unchanged staff account.');
    await choose(p,'Status','All statuses');
    await row(p);
    const statusSelector = p.locator('.st-key-gw_users_status_actions');
    await text(statusSelector,'Inactive').click();
    await expect(button(p,'Save status')).toBeEnabled();
    await shot(18,p,'An unsaved change to Inactive enabled Save status.');
    await click(p,'Save status');
    await choose(p,'Status','Inactive');
    await expect(text(p,/1 of \d+ accounts shown/)).toBeVisible();
    await expect(button(p,'Save status')).toBeDisabled();
    await shot(19,p,'The deactivated account was present in the refreshed Inactive directory and had no pending save.');
    await choose(p,'Status','All statuses');
    await text(statusSelector,'Active').click();
    await click(p,'Save status');
    await choose(p,'Status','Active');
    await expect(text(p,/1 of \d+ accounts shown/)).toBeVisible();
    await add();
    await expect(label(p,'Email address')).toBeVisible();
    await shot(20,p,'Add New User showed the identity, role and required staff branch fields.');
    await expect(button(p,'Create User')).toBeDisabled();
    await shot(21,p,'Create User was disabled with required identity fields empty.');
    await fields('staff_e2e','staff_e2e@example.invalid');
    await expect(text(p,/Duplicate account:/).first()).toBeVisible();
    await shot(22,p,'The form detected an existing username or email and displayed duplicate validation.');
    await enter(p,'Username','casey_demo');
    await enter(p,'Email address','casey_demo@example.invalid');
    await click(p,'Create User');
    await expect(text(p,/casey_demo.*created successfully/)).toBeVisible();
    await shot(23,p,'The application confirmed the unique demonstration account was created.');
    if (await button(p,'← Back to users').isVisible()) await click(p,'← Back to users');
    await choose(p,'Role','All roles');
    await choose(p,'Status','All statuses');
    await filtered('casey_demo');
    await click(p,'Edit User Profile');
    await enter(p,'Last Name','Demo Updated');
    await expect(button(p,'Save Profile Changes')).toBeEnabled();
    await shot(24,p,'A changed profile field enabled Save Profile Changes.');
    await click(p,'Save Profile Changes');
    await expect(p.locator('.gw-users-person').filter({hasText:'Casey Demo Updated'})).toBeVisible();
    await shot(25,p,'The refreshed account details showed the saved profile name Casey Demo Updated.');
    await filtered('limited_e2e');
    await text(p.getByTestId('stCheckbox'),'Users + Configuration access').click();
    await click(p,'Save management access');
    await expect(button(p,'Save management access')).toBeDisabled();
    assert.ok(await label(p,'Users + Configuration access').isChecked());
    await shot(26,p,'The refreshed administrator account showed the saved management access grant checked.');
    await filtered('first_e2e');
    await click(p,'Send Password Reset Email');
    await expect(text(p,/One-time password reset link sent/)).toBeVisible();
    await fs.access(path.join(fixture,'mail/first_e2e@example.invalid'));
    await shot(27,p,'Administrator reset reported a successful send and the local catcher received the message.');
  } finally { await p.close(); }
};
