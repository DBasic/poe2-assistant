// Run in a poe.ninja PoE2 character tab via preview_evaluate (paste the whole file as the expression).
// If poe.ninja data is older than 3 min, run 1 clicks "Refresh character" and returns next: reload the page, run again.
// Otherwise it loads the page's own character JSON, reads QUEST REWARDS (tab "All")
// and downloads everything as one file: ninja-<name>.json. Then: py scripts/update_snapshot.py <downloaded path>
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const text = () => document.body.innerText;
  const lastFetched = () => (text().match(/LAST FETCHED\s*\n([^\n]+)/i) || [])[1] || null;

  const m = location.pathname.match(/^\/poe2\/profile\/([^/]+)\/([^/]+)\/character\/([^/]+)/);
  if (!m) return { error: "not a poe.ninja poe2 character page: " + location.href };
  const [, account, league, name] = m;

  // 1. Character JSON used by the page. The trailing number is a cache version:
  //    any value >= the current one returns the newest data, so use the clock in seconds (milliseconds -> HTTP 400).
  const before = lastFetched();
  const api = `/api/protected/characters/poe2/profile/characters/${account}/${league}/${name}/model/${Math.floor(Date.now() / 1000)}`;
  const res = await fetch(api, { cache: "no-store" });
  if (!res.ok) return { error: `character JSON HTTP ${res.status}`, api };
  const model = await res.json();
  if (!model.charModel.pathOfBuildingExport && model.charModel.hasPathOfBuildingExport) {
    const pobRes = await fetch(`/api/protected/characters/poe2/profile/characters/${account}/${league}/${name}/pob-export/${Math.floor(Date.now() / 1000)}`, { cache: "no-store" });
    if (pobRes.ok) model.charModel.pathOfBuildingExport = (await pobRes.json()).export || null;
  }

  // 2. Data older than 3 min -> click "Refresh character" and ask for a reload + second run
  //    (the rendered quest block stays old until the page reloads). Keep each run < 15 s (preview_evaluate limit).
  const ageMin = (Date.now() - Date.parse(model.charModel.lastCheckedUtc)) / 60000;
  const btn = () => [...document.querySelectorAll("button")].find((b) => /^Refresh/.test(b.innerText.trim()));
  if (ageMin > 3 && btn() && btn().innerText.trim() === "Refresh character") {
    btn().click();
    for (let i = 0; i < 20 && /Refreshing/.test(btn()?.innerText || ""); i++) await sleep(500);
    return { ok: false, next: "Refreshed. Reload this page (preview_navigate to the same URL) and run this script again." };
  }

  // 3. Quest rewards: switch to "All" and take the block text
  const all = [...document.querySelectorAll("button")].find((b) => b.innerText.trim() === "All");
  if (all) { all.click(); await sleep(800); }
  const t = text();
  const qs = t.indexOf("QUEST REWARDS");
  const qe = t.indexOf("\nSkills\n", qs);
  const questText = qs >= 0 && qe > qs ? t.slice(qs, qe) : null;

  // 4. Download one file
  const out = { fetched_at: new Date().toISOString(), url: location.href, api, last_fetched_before: before, last_fetched_after: lastFetched(), quest_all_clicked: !!all, questText, model };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out)], { type: "application/json" }));
  a.download = `ninja-${name}.json`;
  document.body.appendChild(a); a.click(); a.remove();
  return { ok: true, name, last_fetched: out.last_fetched_after, quest_lines: questText ? questText.split("\n").length : 0, bytes: JSON.stringify(out).length };
})()
