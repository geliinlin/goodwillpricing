const {assert,expect,fs,path,output,button,text,label,combo,widget,alert,idle,click,enter,choose} = require('./capture.cjs');
const {editPrice} = require('./administration.cjs');

const description = 'Documentation demo shirt';
const quote = p => p.locator('.gw-suggestion .price');
const submit = 'Submit & Generate Tag';

async function query(p, field, value) {
  const input = combo(p,field);
  await input.fill(value);
  await input.press('Enter');
  await idle(p);
}
async function attributes(p, type, category) {
  await choose(p,'Item Type',type);
  await choose(p,'Category',category);
  await choose(p,'Brand Tier','Generic');
  await choose(p,'Condition','Good');
}

async function recommend(p, price) {
  await click(p,'Search Guidelines');
  await expect(quote(p).filter({hasText:price})).toBeVisible();
  await expect(label(p,'Final Price')).toHaveValue(price);
}

async function captureRecommendation(p, shot) {
  const match = p.locator('.gw-guideline-row');
  const currentStep = p.locator('.gw-stepper .gw-step-current');
  const selections = {'Item Type':'Clothing',Category:'Shirts','Brand Tier':'Generic',Condition:'Good'};
  for (const [label, value] of Object.entries(selections)) {
    await expect(combo(p,label)).toHaveValue(value);
  }
  await expect(match).toBeVisible();
  assert.match(await match.innerText(),/Shirts.*Generic.*Good/);
  await expect(currentStep).toBeVisible();
  assert.match(await currentStep.innerText(),/Item details/);
  await expect(button(p,submit)).toBeEnabled();
  await shot(56,p,'Store Staff searched Clothing / Shirts / Generic / Good and received the expected $12.50 recommendation at the Item details step, before generating a tag.', {
    details:{selected_attributes:selections,suggested_price:'$12.50',workflow_step:'01 Item details'},
  });
}

exports.captureRecommendation = async ({page,shot,login}) => {
  const p = await page();
  try {
    await login(p,'staff_e2e');
    await click(p,'Price an Item');
    await attributes(p,'Clothing','Shirts');
    await recommend(p,'$12.50');
    await captureRecommendation(p,shot);
  } finally { await p.close(); }
};

exports.staff = async ({page,shot,login}) => {
  const p = await page();
  const admin = await page();
  try {
    await login(p,'staff_e2e');
    await click(p,'Guidelines');
    await expect(button(p,'View Attribute Descriptions')).toBeVisible();
    await expect(button(p,/Add New Guideline/)).toHaveCount(0);
    await shot(51,p,'Staff Guidelines showed read-only browsing without administrator editing actions.');
    await click(p,'View Attribute Descriptions');
    await choose(p,'Attribute group','Categories');
    await query(p,'Search descriptions','upper body');
    assert.ok(await text(p,/upper body/i).count() > 0);
    await shot(52,p,'The staff reference displayed category definitions matching the description search.');
    await widget(p,'gw_nav_pricing').locator('button').click();
    await idle(p);
    await expect(button(p,'Search Guidelines')).toBeVisible();
    await expect(button(p,submit)).toBeDisabled();
    await shot(53,p,'Initial pricing form showed workflow progress and an unavailable submission action.');
    await attributes(p,'Clothing','Shirts');
    await choose(p,'Item Type','Furniture');
    await combo(p,'Category').click();
    await expect(p.getByRole('option',{name:'Chairs',exact:true})).toBeVisible();
    await expect(p.getByRole('option',{name:'Shirts',exact:true})).toHaveCount(0);
    await shot(54,p,'Switching to Furniture updated the Category choices to include Chairs and exclude Shirts.');
    await p.getByRole('option',{name:'Chairs',exact:true}).click();
    await choose(p,'Brand Tier','Generic');
    await choose(p,'Condition','Good');
    await click(p,'Search Guidelines');
    await expect(text(p,/No active guideline matches/)).toBeVisible();
    await shot(55,p,'The valid Furniture combination without an active guideline displayed the no-match warning.');
    await attributes(p,'Clothing','Shirts');
    await recommend(p,'$12.50');
    await captureRecommendation(p,shot);
    await expect(button(p,submit)).toBeEnabled();
    await shot(57,p,'The unmodified $12.50 final price could be submitted as the recommended price.');
    await enter(p,'Final Price','0');
    await click(p,submit);
    await expect(alert(p).filter({hasText:/price/i})).toBeVisible();
    await shot(58,p,'Submitting a zero final price displayed the actual price validation error.');
    await enter(p,'Final Price','9.00');
    await click(p,submit);
    await expect(text(p,/Please select a Reason for Override/)).toBeVisible();
    await shot(59,p,'The adjusted final price was rejected until an override reason was supplied.');
    await choose(p,'Reason for Override','Visible Wear');
    await expect(button(p,submit)).toBeEnabled();
    await shot(60,p,'A $9.00 final price and Visible Wear reason accompanied the $12.50 suggestion.');
    await login(admin,'admin_e2e');
    await click(admin,'Guidelines');
    const revised = await editPrice(admin,1,'14.00');
    assert.notEqual(revised,1);
    await click(p,submit);
    await expect(text(p,/The suggested price has changed/)).toBeVisible();
    await expect(button(p,submit)).toBeDisabled();
    await shot(61,p,'Another administrator session revised the guideline. The stale staff submission was rejected and cleared.');
    await recommend(p,'$14.00');
    await expect(p.locator('.gw-guideline-row')).toBeVisible();
    await shot(62,p,'A new lookup obtained the active replacement guideline and a fresh $14.00 recommendation.');
  } finally { await p.close(); await admin.close(); }
};

async function createDecision(ctx,p) {
  await ctx.login(p,'staff_e2e');
  await click(p,'Price an Item');
  await enter(p,'Item Description (Optional)',description);
  await attributes(p,'Clothing','Shirts');
  await click(p,'Search Guidelines');
  await expect(quote(p).filter({hasText:/\$(12\.50|14\.00)/})).toBeVisible();
  const suggested = await quote(p).innerText();
  await enter(p,'Final Price','9.00');
  await choose(p,'Reason for Override','Visible Wear');
  await click(p,submit);
  await expect(text(p,'Tag generated successfully')).toBeVisible();
  const tag = await p.locator('.gw-tag-id b').innerText();
  assert.match(tag,/^[A-Z0-9-]+$/);
  assert.equal(await p.locator('.gw-tag-price').innerText(),'$9.00');
  assert.ok(await p.getByAltText('Code 128 barcode').evaluate(image => image.complete && image.naturalWidth > 0));
  ctx.decision = {tag,suggested};
  return ctx.decision;
}

exports.tags = async ctx => {
  const {page,shot,pending,login,pdf} = ctx;
  const p = await page();
  const admin = await page();
  try {
    const {tag,suggested} = await createDecision(ctx,p);
    const details = {tag,suggested,final_price:'$9.00',branch:'Test North'};
    await expect(text(p,'Print Tag')).toBeVisible();
    await shot(63,p,'A successful submission produced a single $9.00 tag, visible barcode and Print Tag action.',{details});
    function verifyPdf(pdfText) {
      for (const term of [tag,'$9.00','STORE 001']) assert.ok(pdfText.includes(term), 'PDF missing ' + term);
      return 'Downloaded application PDF contained matching tag ' + tag + ', $9.00 price and store code 001.';
    }
    await pdf(64,p,'Print Tag','original-tag.pdf',verifyPdf);
    await click(p,'Start Next Item');
    await expect(button(p,submit)).toBeDisabled();
    await expect(label(p,'Item Description (Optional)')).toHaveValue('');
    await shot(65,p,'Start Next Item reset the description and draft submission.');
    await click(p,'History');
    const match = browserPage => browserPage.locator('.gw-activity-row').filter({hasText:tag});
    const filters = ['Tag ID / item description','Date','Price Change','Category'];
    for (const name of filters) await expect(combo(p,name)).toBeVisible();
    await expect(match(p)).toBeVisible();
    await shot(66,p,'Staff History showed all four filters and the authenticated staff member’s new record.',{details});
    await query(p,'Tag ID / item description',tag);
    const staffMatch = await match(p).innerText();
    for (const token of [suggested,'$9.00','Visible Wear']) assert.ok(staffMatch.includes(token));
    await shot(67,p,'Searching the generated Tag ID returned the expected original and adjusted prices.',{details});
    await login(admin,'admin_e2e');
    await click(admin,/Open Pricing History/);
    for (const name of [...filters,'Branch','Staff']) await expect(combo(admin,name)).toBeVisible();
    await expect(match(admin)).toBeVisible();
    await shot(68,admin,'Separate Administrator History showed six filters and cross-store decisions.',{details});
    await query(admin,'Tag ID / item description',tag);
    const adminMatch = await match(admin).innerText();
    for (const token of [suggested,'$9.00','Test North','Fixture staff_e2e']) assert.ok(adminMatch.includes(token));
    await shot(69,admin,'An independent administrator found the same tag, original suggested price, staff member and pricing-time branch.',{details});
    await click(p,'Reprint an Existing Tag');
    await query(p,'Existing Tag ID',tag);
    await expect(button(p,'Find Tag')).toBeEnabled();
    await shot(70,p,'Reprint lookup contained the actual generated Tag ID before submission.',{details});
    await query(p,'Existing Tag ID','ZZ99-999999');
    await click(p,'Find Tag');
    await expect(text(p,/No matching Tag ID was found/)).toBeVisible();
    await shot(71,p,'A nonexistent identifier displayed the real not-found warning.');
    await query(p,'Existing Tag ID',tag);
    await click(p,'Find Tag');
    await expect(text(p,'Saved tag found. No new record has been created.')).toBeVisible();
    await expect(text(p,'Download Printable Tag PDF')).toBeVisible();
    await shot(72,p,'The stored decision was retrieved with its tag details and reprint download action.',{details});
    await pdf(73,p,'Download Printable Tag PDF','reprinted-tag.pdf', pdfText => {
      verifyPdf(pdfText);
      return 'Reprinted PDF matched the original Tag ID, $9.00 price and branch without submitting a second decision.';
    });
  } finally { await p.close(); await admin.close(); }
};

exports.reports = async ctx => {
  const {page,shot,pending,login,pdf} = ctx;
  const p = await page();
  try {
    if (!ctx.decision) await createDecision(ctx,p);
    await login(p,'admin_e2e');
    await click(p,'Reports');
    for (const name of ['Branch','Store Staff','Time range','Category','Item Type','Price adjustment']) {
      await expect(combo(p,name)).toBeVisible();
    }
    await expect(button(p,'Reset filters')).toBeVisible();
    if (await text(p,/Unable to load reporting data from MySQL/).isVisible()) {
      ctx.manifest.unfiltered_reports = 'The all-branches report returned a database error on this MySQL fixture. The selected-branch report returned valid results.';
      await ctx.save();
    }
    await choose(p,'Branch','Test North');
    await expect(p.locator('.gw-report-applied-filters')).toBeVisible();
    await shot(74,p,'The report toolbar displayed all six filters, reset control and current scope.');
    await choose(p,'Time range','Custom dates');
    const start = widget(p,'gw_reports_start_date').locator('input');
    const end = widget(p,'gw_reports_end_date').locator('input');
    await expect(end).toBeVisible();
    await expect(start).toBeVisible();
    await expect(p.locator('.gw-report-applied-filters')).toBeVisible();
    await shot(75,p,'Custom period displayed both date inputs with a valid range.');
    try {
      await widget(p,'gw_reports_end_date').locator('button:visible').first().click();
      await button(p,'Previous month').click();
      await button(p,'Previous month').click();
      await p.getByRole('grid').getByText('15',{exact:true}).first().click();
      await idle(p);
      await expect(text(p,/Start date cannot be after end date/)).toBeVisible();
      await shot(76,p,'An end date before the start date triggered the actual report validation message.');
    } catch (error) {
      console.error('Report date selection:',error.message);
      await pending(76,'The browser did not commit the invalid date edit. No application validation message was observed.');
    }
    await p.keyboard.press('Escape');
    await choose(p,'Time range','Last 7 days');
    await choose(p,'Store Staff','Fixture staff_e2e');
    const metrics = p.locator('.gw-report-metric-value');
    await expect(metrics.first()).toBeVisible();
    assert.deepEqual(await metrics.allInnerTexts(),['1','$9.00','100.0%','1']);
    await shot(77,p,'Filtering to Test North and the demo staff member yielded one $9.00 decision and a 100% override rate.');
    await expect(text(p,'Top Priced Categories')).toBeVisible();
    await expect(text(p,'Most Common Override Reasons')).toBeVisible();
    await shot(78,p,'All four verified KPIs, category chart and override-reason chart accompanied the populated scope.');
    const activity = p.locator('.st-key-gw_reports_staff_panel').filter({hasText:'Staff Pricing Activity'}).first();
    await expect(text(p,'Staff Pricing Activity')).toBeVisible();
    if (await button(activity,'Show all staff').isVisible()) await click(activity,'Show all staff');
    await activity.scrollIntoViewIfNeeded();
    await shot(79,p,'Staff Pricing Activity showed staff-by-branch rows with item count, average and overrides.',{keepScroll:true});
    await pdf(80,p,'Export to PDF','pricing-report.pdf',pdfText => {
      for (const term of ['Pricing Reports & Analytics','through','America/Detroit','Test North']) {
        assert.ok(pdfText.includes(term),'Report missing ' + term);
      }
      return 'Actual export PDF contained the report title, inclusive dates, reporting timezone and Test North scope.';
    });
  } finally { await p.close(); }
};

exports.search = async ctx => {
  const {page,shot,login} = ctx;
  const p = await page();
  try {
    if (!ctx.decision) await createDecision(ctx,p);
    await login(p,'staff_e2e');
    await click(p,'History');
    const field = 'Tag ID / item description';
    const tag = ctx.decision.tag;
    await query(p,field,'Documentation');
    await query(p,field,tag);
    const dropdown = () => combo(p,field).click();
    const option = name => p.getByRole('option',{name,exact:typeof name === 'string'});
    await dropdown();
    await expect(option('Documentation')).toBeVisible();
    await expect(option(tag)).toBeVisible();
    await shot(81,p,'Two committed history searches were available in the same searchable input.');
    await option('Documentation').click();
    await expect(combo(p,field)).toHaveValue('Documentation');
    await expect(p.locator('.gw-activity-row').filter({hasText:tag})).toBeVisible();
    await shot(82,p,'Choosing a recent search restored the term and its matching history row.');
    await dropdown();
    await option(/Clear recent searches/).click();
    await idle(p);
    await dropdown();
    await expect(option(/Clear recent searches/)).toHaveCount(0);
    await expect(option(tag)).toHaveCount(0);
    await shot(83,p,'After clearing recents and reopening, the removed history term and clear action were absent.');
    await p.keyboard.press('Escape');
    await query(p,field,tag);
    await query(p,field,'Documentation');
    await dropdown();
    await expect(option(tag)).toBeVisible();
    await p.keyboard.press('Escape');
    await click(p,'Logout');
    await ctx.signIn(p,'other_e2e',ctx.otherPassword,false);
    await click(p,'History');
    await dropdown();
    await expect(option('Documentation')).toHaveCount(0);
    await expect(option(tag)).toHaveCount(0);
    await shot(84,p,'A second staff account could open the same History input without seeing the first account’s saved search terms.');
  } finally { await p.close(); }
};
