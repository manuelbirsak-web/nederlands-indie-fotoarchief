'use strict';

const { chromium } = require('playwright');
const axe = require('axe-core');

const BASE = 'http://127.0.0.1:4173/';

async function main() {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const failures = [];
  const auxiliaryIndexRequests = [];
  page.on('request', request => {
    if (/\/assets\/(nationaal-archief|knil-bewapening|rijksmuseum)\.json(?:\?|$)/.test(request.url())) {
      auxiliaryIndexRequests.push(request.url());
    }
  });

  try {
    let commonsRequests = 0;
    const commonsQueries = [];
    await page.route('https://commons.wikimedia.org/w/api.php**', async route => {
      commonsRequests++;
      commonsQueries.push(new URL(route.request().url()).searchParams.get('gsrsearch') || '');
      const imageUrl = 'https://upload.wikimedia.org/wikipedia/commons/a/ab/indisch-beeldarchief-fixture.jpg';
      const fixture = {
        batchcomplete: true,
        query: { pages: { 1001: {
          pageid: 1001, index: 1,
          title: 'File:Dutch East Indies Java Bandoeng Bandung KNIL Bersiap 1946.jpg',
          imageinfo: [{
            url: imageUrl, thumburl: imageUrl,
            descriptionurl: 'https://commons.wikimedia.org/wiki/File:Indisch_beeldarchief_fixture.jpg',
            mime: 'image/jpeg',
            extmetadata: {
              LicenseUrl: { value: 'https://creativecommons.org/publicdomain/zero/1.0/' },
              LicenseShortName: { value: 'CC0 1.0' },
              DateTimeOriginal: { value: '1946-01-01 00:00:00' },
              ObjectName: { value: 'Dutch East Indies historical photograph' },
              Artist: { value: 'Test fixture' },
              ImageDescription: { value: 'Historical photograph of the Dutch East Indies, Java, Bandoeng Bandung, KNIL military soldier, Bersiap Indonesian National Revolution, daily life people, street building, railway transport, temple culture and landscape.' }
            }
          }]
        }}}
      };
      await route.fulfill({ status: 200, contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*' }, body: JSON.stringify(fixture) });
    });
    await page.route('https://upload.wikimedia.org/**', route => route.fulfill({
      status: 200, contentType: 'image/png',
      body: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j9ZkAAAAASUVORK5CYII=', 'base64')
    }));

    const response = await page.goto(BASE, { waitUntil: 'domcontentloaded', timeout: 45000 });
    if (!response || response.status() !== 200) throw new Error('Homepage did not return HTTP 200');
    await page.waitForFunction(
      () => document.querySelector('#results')?.getAttribute('aria-busy') === 'false',
      null,
      { timeout: 20000 }
    );

    if (!(await page.title()).includes('Indonesië Archief')) failures.push('Homepage title missing');
    const landingChecks = await page.evaluate(() => {
      const familyImage = document.querySelector('#homeLanding .home-card-family img');
      const cards = [...document.querySelectorAll('#homeLanding .home-card-copy h3')].map(node => node.textContent.trim());
      return {
        title: document.querySelector('h1')?.innerText?.replace(/\s+/g, ' ').trim(),
        cards,
        familyImage: familyImage?.getAttribute('src'),
        familyImageAlt: familyImage?.alt,
        familyImageLink: familyImage?.closest('a')?.getAttribute('href')
      };
    });
    if (landingChecks.title !== 'Indonesië Archief') failures.push('Homepage H1 must be Indonesië Archief: ' + JSON.stringify(landingChecks));
    if (landingChecks.cards.join('|') !== 'Familieonderzoek Birsak|Beeldcollecties|Historische beeldcollecties') failures.push('Homepage primary sections are missing or out of order: ' + JSON.stringify(landingChecks.cards));
    if (landingChecks.familyImage !== 'assets/family/IMG_5108.jpeg' || landingChecks.familyImageLink !== '#familyBirsak') failures.push('Family card must use the original Maudy-Ellen photo and link to family research: ' + JSON.stringify(landingChecks));
    if (!/Maudy-Ellen/i.test(landingChecks.familyImageAlt || '')) failures.push('Family image alt text must identify Huis Maudy-Ellen');
    await page.waitForFunction(() => { const image = document.querySelector('#homeLanding .home-card-family img'); return image && image.complete && image.naturalWidth > 0; }, null, { timeout: 15000 });
    if (auxiliaryIndexRequests.length) {
      failures.push('Large auxiliary archive indexes loaded before their sections were approached: ' + JSON.stringify(auxiliaryIndexRequests));
    }
    const familyImageLinkMatches = await page.locator('#homeLanding .home-card-family a').evaluate(link => link.getAttribute('href') === '#familyBirsak');
    if (!familyImageLinkMatches) failures.push('Family image must link to the dedicated Birsak family view');
    try {
      await page.waitForFunction(() => document.querySelectorAll('#results .photo').length > 0, null, { timeout: 20000 });
    } catch (error) {
      const state = await page.evaluate(() => ({
        mainCards: document.querySelectorAll('#results .photo').length,
        mainText: document.querySelector('#results')?.innerText?.slice(0, 500),
        rijksmuseumCount: document.querySelector('#rmCount')?.textContent,
        rijksmuseumCards: document.querySelectorAll('#rmResults .rm-record').length,
        rijksmuseumImages: document.querySelectorAll('#rmResults .rm-record img').length,
        knilCount: document.querySelector('#knilWeaponsCount')?.textContent
      }));
      throw new Error('Initial gallery did not render a photo: ' + JSON.stringify(state) + '; ' + error.message);
    }
    const waitForLoadedGallery = async () => {
      await page.locator('#results').scrollIntoViewIfNeeded();
      return page.waitForFunction(() => {
      const images = [...document.querySelectorAll('#results .photo img')];
      return document.querySelector('#results')?.getAttribute('aria-busy') === 'false' &&
        images.length > 0 && images.some(image => image.complete && image.naturalWidth > 0);
    }, null, { timeout: 20000 });
    };
    await page.locator('#homeLanding .home-card-image').click();
    await page.waitForFunction(() => document.body.classList.contains('family-view') && !document.querySelector('#familyBirsak').hidden, null, { timeout: 5000 });
    await page.locator('#nav [data-view="home"]').click();
    await waitForLoadedGallery();

    for (const view of ['home', 'indies', 'java', 'bandung', 'knil', 'bersiap', 'daily']) {
      const requestsBefore = commonsRequests;
      await page.locator('#nav [data-view="' + view + '"]').click();
      await waitForLoadedGallery();
      const galleryCheck = await page.evaluate(() => ({
        cards: document.querySelectorAll('#results .photo').length,
        loadedImages: [...document.querySelectorAll('#results .photo img')].filter(img => img.complete && img.naturalWidth > 0).length
      }));
      if (commonsRequests <= requestsBefore) failures.push('Tab switch did not request fresh Commons results for ' + view);
      if (galleryCheck.cards < 1 || galleryCheck.loadedImages < 1) failures.push('Historical photos did not render/load for ' + view + ': ' + JSON.stringify(galleryCheck));
      const activeQuery = commonsQueries.at(-1) || '';
      if (view === 'knil' && (!/marechaussee/i.test(activeQuery) || !/klewang/i.test(activeQuery) || !/Nederlandsch-Indisch Leger/i.test(activeQuery) || !/ML-KNIL/i.test(activeQuery))) failures.push('KNIL search query is missing historically specific military terminology: ' + activeQuery);
      if (view === 'home' && (!/Nederlandsche Oost-Indiën/i.test(activeQuery) || !/gouvernement/i.test(activeQuery) || !/VOC/i.test(activeQuery))) failures.push('Overview search query is missing colonial-era terminology: ' + activeQuery);
      if (view === 'indies' && (!/archipel/i.test(activeQuery) || !/residentie/i.test(activeQuery) || !/interneringskamp/i.test(activeQuery) || !/Kempeitai/i.test(activeQuery) || !/Koetaradja/i.test(activeQuery))) failures.push('Nederlands-Indië search query is missing regional, camp and occupation terminology: ' + activeQuery);
      if (view === 'java' && (!/Tjimahi/i.test(activeQuery) || !/Soekaboemi/i.test(activeQuery) || !/Tasikmalaja/i.test(activeQuery) || !/Tjilatjap/i.test(activeQuery))) failures.push('Java search query is missing historical place spellings: ' + activeQuery);
      if (view === 'bandung' && (!/Tjihapit/i.test(activeQuery) || !/Technische Hoogeschool/i.test(activeQuery) || !/Soekamiskin/i.test(activeQuery) || !/Depot Mobiele Artillerie/i.test(activeQuery))) failures.push('Bandoeng search query is missing local historical terminology: ' + activeQuery);
      if (view === 'daily' && (!/romusha/i.test(activeQuery) || !/pasar/i.test(activeQuery) || !/waroeng/i.test(activeQuery) || !/Vreemde Oosterlingen/i.test(activeQuery) || !/rubberplantage/i.test(activeQuery) || !/Atjeh/i.test(activeQuery))) failures.push('Daily-life search query is missing Indonesian cultural and social vocabulary: ' + activeQuery);
      if (view === 'bersiap' && (!/pemuda/i.test(activeQuery) || !/laskar/i.test(activeQuery) || !/Politionele Actie/i.test(activeQuery) || !/NICA/i.test(activeQuery) || !/RAPWI/i.test(activeQuery))) failures.push('Bersiap search query is missing Indonesian independence-era terminology: ' + activeQuery);
      if (view === 'home' && (!/cultuurstelsel/i.test(activeQuery) || !/ethische politiek/i.test(activeQuery) || !/slavernij/i.test(activeQuery))) failures.push('Overview search query is missing Nedindie period and social-history terminology: ' + activeQuery);
      if (view === 'java' && (!/Soerakarta/i.test(activeQuery) || !/Djocja/i.test(activeQuery) || !/Preanger/i.test(activeQuery))) failures.push('Java search query is missing regional and historical place terminology: ' + activeQuery);
      if (view === 'bandung' && (!/Bandung Lautan Api/i.test(activeQuery) || !/Gedung Merdeka/i.test(activeQuery))) failures.push('Bandoeng search query is missing local historical events and sites: ' + activeQuery);
      if (view === 'knil' && (!/PETA/i.test(activeQuery) || !/Mariniersbrigade/i.test(activeQuery) || !/Stoottroepen/i.test(activeQuery))) failures.push('Military search query is missing PETA and post-war unit terminology: ' + activeQuery);
      if (view === 'bersiap' && (!/Madioen-opstand/i.test(activeQuery) || !/Renville-overeenkomst/i.test(activeQuery) || !/soevereiniteitsoverdracht/i.test(activeQuery))) failures.push('Bersiap search query is missing chronology and agreement terminology: ' + activeQuery);
      if (view === 'daily' && (!/adat/i.test(activeQuery) || !/batik/i.test(activeQuery) || !/gamelan/i.test(activeQuery) || !/njai/i.test(activeQuery))) failures.push('Daily-life search query is missing cultural and social-history terminology: ' + activeQuery);
    }

    await page.locator('#nav [data-view="home"]').click();
    await waitForLoadedGallery();
    let requestsBefore = commonsRequests;
    await page.locator('#period').selectOption('1945-1950');
    await waitForLoadedGallery();
    if (commonsRequests <= requestsBefore) failures.push('Changing the year filter did not reload photo results');

    for (const topic of ['city', 'people', 'military', 'transport', 'culture', 'nature']) {
      requestsBefore = commonsRequests;
      await page.locator('#topic').selectOption(topic);
      await waitForLoadedGallery();
      if (commonsRequests <= requestsBefore) failures.push('Changing topic filter did not reload photo results for ' + topic);
    }

    await page.locator('#nav [data-view="java"]').click();
    await page.locator('#places [data-place="bandung"]').click();
    await waitForLoadedGallery();
    await page.locator('#nav [data-view="bandung"]').click();
    await page.locator('#bandungTopics [data-term="Bragaweg"]').click();
    await waitForLoadedGallery();

    await page.locator('#nav [data-view="knil"]').click();
    await page.locator('#period').selectOption('1945-1950');
    await page.locator('#topic').selectOption('military');
    await page.locator('#q').fill('KNIL');
    await page.locator('#go').click();
    await waitForLoadedGallery();
    await page.reload({ waitUntil: 'domcontentloaded' });
    await waitForLoadedGallery();
    const restoredState = await page.evaluate(() => ({
      activeView: document.querySelector('#nav button[aria-current="page"]')?.dataset.view,
      period: document.querySelector('#period')?.value,
      topic: document.querySelector('#topic')?.value,
      query: document.querySelector('#q')?.value,
      saved: JSON.parse(localStorage.getItem('indisch-beeldarchief-ui-state-v1') || 'null')
    }));
    if (restoredState.activeView !== 'knil' || restoredState.period !== '1945-1950' ||
        restoredState.topic !== 'military' || restoredState.query !== 'KNIL' || restoredState.saved?.view !== 'knil') {
      failures.push('Browser refresh did not restore the selected tab and filters: ' + JSON.stringify(restoredState));
    }

    await page.locator('#nav [data-view="home"]').click();
    await page.locator('#reset').click();
    await waitForLoadedGallery();

    await page.locator('#knilWeapons').scrollIntoViewIfNeeded();
    await page.waitForFunction(() => /136 bronrecords/.test(document.querySelector('#knilWeaponsCount')?.textContent || ''), null, { timeout: 20000 });
    const knilInitial = await page.evaluate(() => ({
      cards: document.querySelectorAll('#knilWeaponsResults .record-card').length,
      images: document.querySelectorAll('#knilWeaponsResults img').length,
      publicDomainLabels: [...document.querySelectorAll('#knilWeaponsResults .tag')].filter(x => x.textContent.includes('Publiek Domein · gecontroleerd')).length,
      sourceLinks: [...document.querySelectorAll('#knilWeaponsResults a')].every(a => a.href.startsWith('https://proxy.handle.net/10648/'))
    }));
    if (knilInitial.cards !== 12 || knilInitial.images !== 0 || knilInitial.publicDomainLabels !== 12 || !knilInitial.sourceLinks) {
      failures.push('KNIL rights-verified source index initial page failed: ' + JSON.stringify(knilInitial));
    }
    await page.locator('#knilWeaponsMore').click();
    const knilPaged = await page.locator('#knilWeaponsResults .record-card').count();
    if (knilPaged !== 24) failures.push('KNIL source index pagination expected 24 records, found ' + knilPaged);
    await page.locator('#rmArchive').scrollIntoViewIfNeeded();
    await page.waitForFunction(() => /objecten/.test(document.querySelector('#rmCount')?.textContent || ''), null, { timeout: 20000 });
    const rmCards = await page.locator('#rmResults .rm-record').count();
    if (rmCards < 1) failures.push('Rijksmuseum metadata index did not load when its section was approached.');

    for (const width of [320, 360, 390, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      await page.waitForTimeout(100);
      const dimensions = await page.evaluate(() => {
        const viewport = document.documentElement.clientWidth;
        const offenders = [...document.querySelectorAll('body *')].map(el => {
          const rect = el.getBoundingClientRect();
          return {tag:el.tagName.toLowerCase(),id:el.id,className:typeof el.className==='string'?el.className:'',left:Math.round(rect.left),right:Math.round(rect.right),width:Math.round(rect.width),scrollWidth:el.scrollWidth,clientWidth:el.clientWidth};
        }).filter(x => x.width > 0 && (x.left < -1 || x.right > viewport + 1)).sort((a,b)=>b.right-a.right).slice(0,12);
        return {viewport,document:document.documentElement.scrollWidth,body:document.body.scrollWidth,offenders};
      });
      if (dimensions.document > dimensions.viewport + 1 || dimensions.body > dimensions.viewport + 1) {
        failures.push('Horizontal overflow at ' + width + 'px: ' + JSON.stringify(dimensions));
      }
    }

    await page.setViewportSize({ width: 390, height: 844 });
    await page.locator('#nav [data-view="family"]').click();
    await page.locator('#familyBirsak').waitFor({ state: 'visible' });
    await page.locator('#deepSearch').waitFor({ state: 'visible' });
    await page.locator('#familyBirsak').scrollIntoViewIfNeeded();
    await page.locator('#familyBirsak img').evaluateAll(images => images.forEach(image => { image.loading = 'eager'; }));
    await page.waitForFunction(() =>
      [...document.querySelectorAll('#familyBirsak img')].length === 2 &&
      [...document.querySelectorAll('#familyBirsak img')].every(img => img.complete && img.naturalWidth > 0),
      null,
      { timeout: 30000 }
    );

    const familyChecks = await page.evaluate(() => ({
      imageCount: document.querySelectorAll('#familyBirsak img').length,
      sourceLinks: document.querySelectorAll('#deepLinks a').length,
      hasPublicChangelogLink: [...document.querySelectorAll('footer a')].some(a => /CHANGELOG/i.test(a.href)),
      hasEditorialCorrectionNote: /eerdere lezing|correctiebericht|wijzigingsnotitie|de aangeleverde originele scan toont/i.test(document.querySelector('#familyBirsak').innerText)
    }));
    if (familyChecks.imageCount !== 2) failures.push('Both original family photos are not visible');
    if (familyChecks.sourceLinks !== 16) failures.push('Expected 16 Deep Search source links, found ' + familyChecks.sourceLinks);
    if (familyChecks.hasPublicChangelogLink) failures.push('Public website still exposes a change-log link');
    if (familyChecks.hasEditorialCorrectionNote) failures.push('Editorial correction note leaked into the family photo page');

    const passportResponse = await page.goto(BASE + 'research/paspoortaanvragen.html', { waitUntil: 'domcontentloaded' });
    if (!passportResponse || passportResponse.status() !== 200) failures.push('Passport archive page did not return HTTP 200');
    await page.waitForFunction(() => document.querySelectorAll('main .scan-card img').length === 52, null, { timeout: 10000 });
    await page.locator('main').scrollIntoViewIfNeeded();
    const passportChecks = await page.locator('main .scan-card').evaluateAll(cards => {
      const images = cards.map(card => card.querySelector('img')).filter(Boolean);
      const directImageLinks = cards.filter(card => {
        const link = card.querySelector('a[href]');
        const image = card.querySelector('img');
        return link && image && new URL(link.href).href === new URL(image.src).href;
      }).length;
      const sampleIndexes = [...new Set([0, 1, 10, 20, 30, 40, 51].filter(index => index < images.length))];
      sampleIndexes.forEach(index => { images[index].loading = 'eager'; });
      return { imageCount: images.length, directImageLinks, sampleIndexes };
    });
    if (passportChecks.imageCount !== 52) failures.push('Passport archive must show all 52 unique CBG scans; found ' + passportChecks.imageCount);
    if (passportChecks.directImageLinks !== 52) failures.push('Every passport scan must link directly to its exact image; verified ' + passportChecks.directImageLinks + '/52');
    await page.waitForFunction(indexes => indexes.every(index => {
      const image = document.querySelectorAll('main .scan-card img')[index];
      return image && image.complete && image.naturalWidth > 0;
    }), passportChecks.sampleIndexes, { timeout: 30000 });
    await page.goto(BASE + 'research/familie-birsak-genealogie.html', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelectorAll('img').length === 3, null, { timeout: 10000 });
    await page.locator('body').evaluate(() => document.querySelectorAll('img').forEach(image => { image.loading = 'eager'; }));
    await page.waitForFunction(() =>
      [...document.querySelectorAll('img')].length === 3 &&
      [...document.querySelectorAll('img')].every(img => img.complete && img.naturalWidth > 0),
      null,
      { timeout: 30000 }
    );
    const genealogyImageCount = await page.locator('img').count();
    if (genealogyImageCount !== 3) failures.push('Genealogy dossier must show the original civil-service and civil-register scans; found ' + genealogyImageCount);
    const familyStoryChecks = await page.evaluate(() => {
      const headings = [...document.querySelectorAll('main h2')].map(node => node.innerText.trim());
      const story = headings.indexOf('Het verhaal van de familie');
      const sources = headings.indexOf('Bronnen en verdieping');
      const administration = headings.indexOf('Bronstatus en onderzoeksadministratie');
      return {
        title: document.querySelector('h1')?.innerText?.trim(),
        storyFirst: story === 0,
        sourceAfterStory: sources > story,
        administrationLast: administration > sources,
        hasVersionBanner: /Versie 18 november 2026/.test(document.body.innerText),
        hasPrimaryFamilyLine: /Johan|Johannes Birsak/.test(document.querySelector('section[aria-labelledby="verhaal"]')?.innerText || '')
      };
    });
    if (familyStoryChecks.title !== 'Familie Birsak' || !familyStoryChecks.storyFirst ||
        !familyStoryChecks.sourceAfterStory || !familyStoryChecks.administrationLast ||
        familyStoryChecks.hasVersionBanner || !familyStoryChecks.hasPrimaryFamilyLine) {
      failures.push('Genealogy page must lead with the family narrative and place source/administrative details afterwards: ' + JSON.stringify(familyStoryChecks));
    }

    await page.goto(BASE + 'research/kinderen-ernanie-caroline-birsak.html', { waitUntil: 'domcontentloaded' });
    const childrenText = await page.locator('body').innerText();
    if (!childrenText.includes('De zeven onderbouwde kinderen') ||
        !childrenText.includes('Ernest Carl Jacobus Birsak') ||
        !childrenText.includes('Alfride Hendrik Birsak')) {
      failures.push('The first-generation family page is missing its current seven-child evidence state.');
    }

    await page.goto(BASE + 'research/kleinkinderen-ernanie-caroline-birsak.html', { waitUntil: 'domcontentloaded' });
    const descendantsText = await page.locator('body').innerText();
    if (!['Helène Birsak','Harrie Birsak','Ronnie Birsak','Peter Birsak','Peter Alexander Birsak'].every(name => descendantsText.includes(name))) {
      failures.push('The descendants page is missing family-supplied children or distinct documented Peter identities.');
    }

    await page.goto(BASE + 'research/ifa-birsak-dossier.html', { waitUntil: 'domcontentloaded' });
    const ifaHeadings = await page.locator('main h2').allInnerTexts();
    if (!ifaHeadings[0]?.includes('Belangrijkste bevinding') ||
        ifaHeadings.findIndex(h => h.includes('Bronbestand en leeswijzer')) <= 0) {
      failures.push('IFA page must lead with family findings and move source methodology to the end.');
    }

    await page.goto(BASE + 'research/15e-bataljon-tjikoedapateuh.html', { waitUntil: 'domcontentloaded' });
    const militaryHeadings = await page.locator('h2').allInnerTexts();
    if (!await page.locator('h1').innerText().then(t => t.includes('Hubert Manuel Birsak')) ||
        !militaryHeadings[0]?.includes('De oorlogsjaren')) {
      failures.push('Military dossier must lead with Hubert’s wartime story before document galleries.');
    }

    await page.goto(BASE, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(
      () => document.querySelector('#results')?.getAttribute('aria-busy') === 'false',
      null,
      { timeout: 20000 }
    );

    const rightsChecks = await page.evaluate(() => ({
      cc0: isReusableCommonsLicense({ LicenseUrl: { value: 'https://creativecommons.org/publicdomain/zero/1.0/' } }),
      publicDomainMark: isReusableCommonsLicense({ LicenseUrl: { value: 'https://creativecommons.org/publicdomain/mark/1.0/' } }),
      ccBySa: isReusableCommonsLicense({ LicenseUrl: { value: 'https://creativecommons.org/licenses/by-sa/4.0/' } }),
      copyrightNotEvaluated: isReusableCommonsLicense({ LicenseUrl: { value: 'http://rightsstatements.org/page/CNE/1.0/' } }),
      missing: isReusableCommonsLicense({})
    }));
    if (!rightsChecks.cc0 || !rightsChecks.publicDomainMark || !rightsChecks.ccBySa || rightsChecks.copyrightNotEvaluated || rightsChecks.missing) {
      failures.push('Commons image-rights allowlist failed: ' + JSON.stringify(rightsChecks));
    }

    await page.addScriptTag({ path: require.resolve('axe-core/axe.min.js') });
    for (const view of ['home', 'family']) {
      if (view === 'home') await page.locator('#nav [data-view="home"]').click();
      else await page.locator('#nav [data-view="family"]').click();
      const audit = await page.evaluate(async () => {
        const result = await axe.run(document, {
          runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] }
        });
        return result.violations
          .filter(item => ['critical', 'serious'].includes(item.impact))
          .map(item => ({
            id: item.id,
            impact: item.impact,
            description: item.description,
            nodes: item.nodes.map(node => ({
              target: node.target,
              html: node.html,
              summary: node.failureSummary
            }))
          }));
      });
      if (audit.length) failures.push('Axe serious/critical violations on ' + view + ': ' + JSON.stringify(audit));
    }

    if (failures.length) throw new Error(failures.join('\n'));
    console.log('PASS: desktop/mobile layout, family images, Deep Search links, clean public photo page, and axe WCAG checks.');
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
