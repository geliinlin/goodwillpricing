const {assert,expect,button,text,label,combo,widget,alert,idle,click,enter,choose,row} = require('./capture.cjs');

async function query(p, field, value) {
  const input = combo(p,field);
  await input.fill(value);
  await input.press('Enter');
  await idle(p);
}

exports.configuration = async ({page,shot,login}) => {
  const p = await page();
  try {
    const section = async name => {
      await text(widget(p,'gw_config_section'),name).click();
      await idle(p);
    };
    const status = async name => {
      const expand = text(p,'Status management · preserve history');
      if (!(await button(p,name).isVisible())) await expand.click();
      const check = label(p,'Confirm ' + name.toLowerCase());
      await check.press('Space');
      await idle(p);
      if (!(await button(p,name).isVisible())) await expand.click();
      await expect(button(p,name)).toBeEnabled();
      await click(p,name);
    };
    await login(p,'admin_e2e');
    await click(p,'Configuration');
    await expect(button(p,'+ Add Item Type')).toBeVisible();
    await expect(text(p,'Master Data Editor')).toBeVisible();
    await shot(28,p,'Item Types displayed the taller records grid, toolbar, status counts and editor.');
    await section('Categories');
    await choose(p,'Item Type','Clothing');
    await expect(button(p,'+ Add Category')).toBeVisible();
    await shot(29,p,'The Categories records were scoped to Clothing.');
    await section('Brand Tiers');
    await choose(p,'Item Type','Clothing');
    await expect(button(p,'+ Add Brand Tier')).toBeVisible();
    await shot(30,p,'Brand Tiers displayed the selected Clothing parent filter and scoped records.');
    await section('Item Conditions');
    await expect(button(p,'+ Add Item Condition')).toBeVisible();
    await shot(31,p,'Item Conditions displayed the fixture condition and its status.');
    await section('Branches');
    await expect(button(p,'+ Add Branch')).toBeVisible();
    await shot(32,p,'Branches displayed the synthetic stores and address and staff columns.');
    await section('Categories');
    await click(p,'+ Add Category');
    await expect(label(p,'Name')).toBeVisible();
    await expect(combo(widget(p,'gw_config_editor_categories'),'Item Type')).toBeVisible();
    await shot(34,p,'Add Category displayed the required name and parent item type controls.');
    await expect(button(p,'Create')).toBeDisabled();
    await shot(38,p,'Create was disabled while a required category name was empty.');
    await enter(p,'Name','Documentation Demo Category');
    await choose(p,'Item Type','Clothing',widget(p,'gw_config_editor_categories'));
    await click(p,'Create');
    await expect(text(p,/Categories entry #\d+ created/)).toBeVisible();
    await shot(35,p,'The configuration workspace confirmed creation of the demonstration category.');
    await query(p,'Search','Documentation Demo Category');
    await row(p,0);
    await expect(button(p,'Save Changes')).toBeVisible();
    await label(p,'Description (optional)').fill('Demonstration description for capture.');
    await label(p,'Description (optional)').press('Tab');
    await idle(p);
    await expect(button(p,'Save Changes')).toBeEnabled();
    await shot(36,p,'Editing the description enabled Save Changes.');
    await click(p,'Save Changes');
    await expect(text(p,/Entry #\d+ updated/)).toBeVisible();
    await shot(37,p,'Configuration confirmed the category description update.');
    await section('Change History');
    await expect(text(p,'Recent configuration changes')).toBeVisible();
    await expect(p.getByTestId('stDataFrame')).toBeVisible();
    await shot(33,p,'Change History displayed the audit rows for the captured category operations.');
    await section('Categories');
    await query(p,'Search','Documentation Demo Category');
    await row(p);
    await status('Deactivate entry');
    await expect(text(p,/Entry #\d+ status updated/)).toBeVisible();
    if (!(await button(p,'Reactivate entry').isVisible())) await text(p,'Status management · preserve history').click();
    await expect(button(p,'Reactivate entry')).toBeVisible();
    await shot(40,p,'Unreferenced demo category was deactivated and now offers Reactivate entry.');
    await query(p,'Search','Shirts');
    await row(p);
    await status('Deactivate entry');
    await expect(text(p,/Cannot deactivate while active pricing guidelines use this value/)).toBeVisible();
    await shot(39,p,'Configuration rejected confirmed deactivation of a category used by an active guideline.');
  } finally { await p.close(); }
};

const editor = p => widget(p,'gw_guideline_editor_panel');
const save = p => click(editor(p),'Save Guideline');
const setPrice = (p,value) => enter(editor(p),'Suggested price ($)',value);
const heading = (p,name) => editor(p).getByRole('heading',{name,exact:true});

async function addGuideline(p,type,category,price) {
  await click(p,/Add New Guideline/);
  await choose(p,'Item type',type,editor(p));
  await choose(p,'Category',category,editor(p));
  await choose(p,'Brand','Generic',editor(p));
  await choose(p,'Condition','Good',editor(p));
  await setPrice(p,price);
  await expect(button(editor(p),'Save Guideline')).toBeEnabled();
}

async function guidelineSaved(p) {
  const notice = text(p,/Guideline #\d+ saved successfully/);
  await expect(notice).toBeVisible();
  return Number((await notice.innerText()).match(/#(\d+)/)[1]);
}

async function filter(p,key,term,display = term) {
  const input = widget(p,'gw_filter_' + key).locator('input');
  await input.click();
  await input.fill(term);
  await p.getByRole('option',{name:display,exact:typeof display === 'string'}).click();
  await idle(p);
}

async function selectId(p,id) {
  await filter(p,'id',String(id),new RegExp('^#?' + id + '$'));
  await row(p);
  await expect(heading(p,'Update Guideline #' + id)).toBeVisible();
}

exports.guidelines = async ({page,shot,pending,login}) => {
  const p = await page();
  try {
    await login(p,'admin_e2e');
    await click(p,'Guidelines');
    await expect(p.locator('.gw-status-legend')).toBeVisible();
    await shot(41,p,'Administrator guidelines displayed totals, filters, sorts, records and editor.');
    try {
      await filter(p,'type','Clothing',/Clothing/);
      await filter(p,'category','Shirts',/Shirts/);
      await widget(p,'gw_sort_type').locator('button:visible').first().click();
      await idle(p);
      await widget(p,'gw_sort_category').locator('button:visible').first().click();
      await idle(p);
      const heading = await widget(p,'gw_sort_category').locator('button:visible').first().innerText();
      assert.match(heading,/Category.*[123]/s);
      await shot(42,p,'Item type and category filters were active with numbered sort priorities.');
    } catch (error) {
      console.error('Guideline sort buttons:', await p.locator('[class*="st-key-gw_sort"] button:visible').allInnerTexts());
      console.error(error.message);
      await pending(42,'The guideline filters applied, but the two numbered sort priorities could not be verified.');
    }
    await login(p,'admin_e2e');
    await click(p,'Guidelines');
    await addGuideline(p,'Furniture','Chairs','15.00');
    await shot(43,p,'A new guideline draft contained a valid Furniture, Chairs, Generic, Good combination and $15.00.');
    await save(p);
    const added = await guidelineSaved(p);
    await shot(44,p,'The application confirmed the newly saved guideline #' + added + '.');
    await addGuideline(p,'Furniture','Chairs','16.00');
    await save(p);
    await expect(alert(p).filter({hasText:/already|duplicate|existing/i})).toBeVisible();
    await shot(47,p,'Saving a duplicate active four-attribute combination displayed the real rejection.');
    await click(editor(p),'Cancel');
    await selectId(p,added);
    await expect(button(editor(p),'Save Guideline')).toBeDisabled();
    await expect(button(editor(p),'Cancel')).toBeEnabled();
    await shot(45,p,'Save Guideline was disabled for an unchanged record and Cancel was available.');
    await setPrice(p,'0');
    await save(p);
    await expect(text(p,/Price must be between/)).toBeVisible();
    await shot(46,p,'Submitting a zero price triggered the guideline price-range error.');
    await setPrice(p,'18.00');
    await expect(text(p,/create a new version and deactivate/)).toBeVisible();
    await expect(button(editor(p),'Save Guideline')).toBeEnabled();
    await shot(48,p,'Changing the price enabled Save Guideline and displayed the versioning explanation.');
    await save(p);
    const revision = await guidelineSaved(p);
    assert.notEqual(added,revision);
    await filter(p,'id',String(revision),new RegExp('^#?' + revision + '$'));
    await shot(49,p,'The grid displayed original #' + added + ' and replacement #' + revision + ' together.');
    await login(p,'admin_e2e');
    await click(p,'Guidelines');
    await selectId(p,revision);
    await text(editor(p),'Inactive').click();
    await save(p);
    assert.equal(await guidelineSaved(p),revision);
    await shot(50,p,'The change to Inactive saved against the same guideline ID #' + revision + '.');
  } finally { await p.close(); }
};

exports.selectId = selectId;
exports.editPrice = async (p,id,price) => {
  await selectId(p,id);
  await setPrice(p,price);
  await save(p);
  return guidelineSaved(p);
};
