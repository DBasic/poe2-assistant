// Runs a filled sell_search.js against a made-up trade2 in made-up time. Called by sell_check.py --test, no network:
//   node sell_search_test.js <sell-search.json to write> <site JSON> < sell-search.js
// site: {start, login, others: [times of the user's searches], refuse: [kind, n-th request], total: lots per search, bad: name of an item refused with 400}
const fs = require("node:fs");
const [, , target, siteText] = process.argv;
const site = { login: true, others: [], refuse: [], total: 3, ...JSON.parse(siteText) };
const LIMITS = {
  search: { Ip: [[8, 10, 60], [15, 60, 120], [60, 300, 1800], [600, 21600, 3600]], Account: [[3, 5, 60]] },
  fetch: { Ip: [[12, 4, 60], [16, 12, 60], [100, 300, 300], [1000, 10800, 1800]], Account: [[6, 4, 10]] },
};
let now = site.start * 1000;
let worst = 0;
let refusedAt = 0;
let sentAfterRefusal = 0;
const sent = { search: [], fetch: [] };

Date.now = () => now;
globalThis.Worker = class { postMessage(ms) { now += ms; queueMicrotask(() => this.onmessage()); } };
Object.defineProperty(globalThis, "navigator", { value: {} });
globalThis.window = globalThis;
globalThis.Blob = class { constructor(parts) { this.text = parts.join(""); } };
globalThis.URL = { createObjectURL: (blob) => blob.text };
globalThis.document = { createElement: () => ({ click() { fs.writeFileSync(target, this.href); }, remove() {} }), body: { appendChild() {} } };
globalThis.fetch = async (url, options) => {
  const kind = url.includes("/search/") ? "search" : "fetch";
  now += 500;
  const t = now / 1000;
  if (refusedAt) sentAfterRefusal++;
  sent[kind].push(t);
  const headers = new Map([["x-rate-limit-rules", site.login ? "Account,Ip" : "Ip"]]);
  for (const [rule, limits] of Object.entries(LIMITS[kind])) {
    const all = [...sent[kind], ...(kind === "search" ? site.others : [])];
    const used = limits.map(([, seconds]) => all.filter((x) => x > t - seconds && x <= t).length);
    worst = Math.max(worst, ...limits.map(([most], i) => used[i] / most));
    headers.set(`x-rate-limit-${rule.toLowerCase()}`, limits.map((x) => x.join(":")).join(","));
    headers.set(`x-rate-limit-${rule.toLowerCase()}-state`, limits.map(([, seconds], i) => `${used[i]}:${seconds}:0`).join(","));
  }
  const get = { get: (name) => headers.get(name.toLowerCase()) ?? null };
  if (worst > 1 || (site.refuse[0] === kind && site.refuse[1] === sent[kind].length)) {
    refusedAt = t;
    headers.set("retry-after", "1800");
    return { ok: false, status: 429, headers: get, text: async () => "Rate limit exceeded" };
  }
  if (site.bad && options?.body?.includes(`"${site.bad}"`)) return { ok: false, status: 400, headers: get, text: async () => "Invalid query" };
  const lot = (i) => ({ id: `lot${i}`, item: { explicitMods: ["a [Mod|mod]"] }, listing: { price: { amount: 7, currency: "exalted" }, fee: 1, account: { name: "SELLER" } } });
  const answer = kind === "search" ? { id: "q", total: site.total, result: ["a", "b", "c"] } : { result: [lot(1), lot(2), null, lot(3)] };
  return { ok: true, status: 200, headers: get, json: async () => answer };
};

const first = eval(fs.readFileSync(0, "utf8"));
const again = first.error ? null : window.sellSearch();
const report = () => {
  const status = window.sellSearch();
  if (!status.stopped) return setImmediate(report);
  setImmediate(() => console.log(JSON.stringify({ first, again, status, sent: sent.search, fetches: sent.fetch.length, worst, sentAfterRefusal, end: now / 1000 })));
};
report();
