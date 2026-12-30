// Run in a trade2 tab opened on the user's own-lots link, via preview_evaluate (paste the whole file as the expression).
// Repeats the search packed in the link, oldest lots first, and downloads the lots listed more than MIN_DAYS ago as my-lots.txt:
// in-game item text plus "Note" (price) and "Listed" (time). Then run scripts/sell_check.py <downloaded path> (in this skill dir)
// PoE2 Market holds a copy of `plain` and `itemText` (soft/poe2-market/src-tauri/src/shell/page/item_text.js); its tests fail when they differ.
(async () => {
  const MIN_DAYS = 2;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const [, league, packed] = location.pathname.match(/^\/trade2\/search\/poe2\/([^/]+)\/(H4sI[^/]+)$/) || [];
  if (!packed) return { error: "not a trade2 link with a packed search: " + location.href };
  const call = async (url, body) => {
    const r = await fetch(url, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (!r.ok) throw new Error(`HTTP ${r.status}, Retry-After ${r.headers.get("retry-after")} s: ${(await r.text()).slice(0, 200)}`);
    return r.json();
  };

  const plain = (s) => s.replace(/\[(?:[^\]|]*\|)?([^\]]*)\]/g, "$1");
  const itemText = ({ item: it, listing: l }) => {
    const props = (it.properties || []).map((p) => [plain(p.name), (p.values || []).map((v) => v[0]).join(", ")]);
    const cls = props.length && !props[0][1] ? props.shift()[0] : "?";
    // One header per affix: a hybrid affix gives two stats, and one stat may be the sum of two affixes (it goes to the best tier).
    const affixes = new Map();
    for (const m of ["fracturedMods", "explicitMods", "desecratedMods", "craftedMods"].flatMap((k) => it[k] || [])) {
      const heads = (m.mods || []).filter((x) => /^[PS]\d/.test(x.tier || "")).sort((a, b) => a.tier.slice(1) - b.tier.slice(1))
        .map((x) => `{ ${x.tier[0] === "P" ? "Prefix" : "Suffix"} Modifier "${x.name}" (Tier: ${x.tier.slice(1)}) }`);
      if (!heads.length) heads.push("--------"); // a unique's mod has no tier
      heads.forEach((h) => affixes.has(h) || affixes.set(h, new Set()));
      affixes.get(heads[0]).add(plain(m.description));
    }
    const other = (k) => (it[k] || []).map((m) => plain(m.description));
    return [
      `Item Class: ${cls}`, `Rarity: ${it.rarity || "Currency"}`, ...[it.name, it.typeLine].filter(Boolean).map(plain), "--------",
      ...props.map(([n, v]) => `${n}: ${v}`), "--------", `Item Level: ${it.ilvl}`, "--------",
      ...other("enchantMods"), ...other("implicitMods"), ...other("runeMods"), "--------",
      ...[...affixes].flatMap(([h, lines]) => [h, ...lines]), "--------",
      ...(it.corrupted ? ["Corrupted", "--------"] : []),
      `Note: ${l.price ? `${l.price.type} ${l.price.amount} ${l.price.currency}` : "no price"}`, `Listed: ${l.indexed}`,
    ].join("\n");
  };

  try {
    const gz = Uint8Array.from(atob(packed.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
    const query = JSON.parse(await new Response(new Blob([gz]).stream().pipeThrough(new DecompressionStream("gzip"))).text());
    const found = await call(`/api/trade2/search/poe2/${league}`, { query: query.query || query, sort: { indexed: "asc" } });
    const isOld = (x) => Date.now() - Date.parse(x.listing.indexed) > MIN_DAYS * 864e5;
    const old = [];
    for (let i = 0; i < found.result.length; i += 10) {
      await sleep(1100);
      const lots = (await call(`/api/trade2/fetch/${found.result.slice(i, i + 10).join(",")}?query=${found.id}&realm=poe2`)).result.filter(Boolean);
      old.push(...lots.filter(isOld));
      if (!lots.every(isOld)) break; // oldest first: the rest is younger
    }
    if (old.length) {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([old.map(itemText).join("\n\n")], { type: "text/plain" }));
      a.download = "my-lots.txt";
      document.body.appendChild(a); a.click(); a.remove();
    }
    return { total: found.total, old: old.length, younger_skipped: found.total - old.length, items: old.map((x) => `${x.item.name || x.item.typeLine} | ${x.item.note} | ${x.listing.indexed}`) };
  } catch (e) { return { error: String(e) }; }
})()
