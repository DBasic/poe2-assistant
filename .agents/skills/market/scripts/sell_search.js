// The searches of a long sell_check.py run, sent from a trade2 tab where the user is logged in. Do not run this file: sell_check.py fills in JOB
// and writes a ready copy; that one goes whole into the page (preview_evaluate or the console). It returns at once and works on in the page.
// `sellSearch()` there shows the progress, `sellSearch("stop")` ends it. At the end, or after any error, it downloads sell-search.json with all
// it has found, for sell_check.py --found=<file>. It reads rate limit headers only, never cookies, and leaves the sellers' names out.
(() => {
  const JOB = null; // {league, items: [{enough, query, more: [changes to query, ...]}, ...]}
  const SHARE = 0.4; // of every limit, all requests of this IP included: that is 80% of the lower limits without a login, which the same requests fill
  const GAP = 5; // least seconds between searches
  const MAX_WAIT = 660; // a longer pause ends the check: only the windows of hours need it
  if (window.sellSearch && !window.sellSearch().stopped) return { error: "a check already runs in this tab", ...window.sellSearch() };

  const now = () => Date.now() / 1000;
  const state = { found: [], times: [], items: 0, stopped: "", rejected: null, retry: 0, next: 0 };
  const seen = new Map(); // equal searches are sent once
  const windows = { search: new Map(), fetch: new Map() }; // "Ip 300" -> {ours, seconds, times}
  let wait = (ms) => new Promise((r) => setTimeout(r, ms));
  try { // a browser may slow the timers of a hidden tab down to one a minute, but not those of a worker
    const worker = new Worker(URL.createObjectURL(new Blob(["onmessage = (e) => setTimeout(() => postMessage(0), e.data)"])));
    wait = (ms) => new Promise((r) => { worker.onmessage = worker.onerror = r; worker.postMessage(ms); });
  } catch { /* no worker here */ }

  const stop = (why, retry = 0) => { throw Object.assign(new Error(why), { retry }); };

  // The state counts the requests of everybody: those not ours are taken as made just now, so they leave the window as late as possible.
  const learn = (kind, headers) => {
    for (const rule of (headers.get("x-rate-limit-rules") || "").split(",").map((x) => x.trim()).filter(Boolean)) {
      const used = (headers.get(`x-rate-limit-${rule}-state`) || "").split(",").map((x) => +x.split(":")[0]);
      (headers.get(`x-rate-limit-${rule}`) || "").split(",").forEach((limit, i) => {
        const [most, seconds] = limit.split(":").map(Number);
        if (!most || !seconds || !Number.isFinite(used[i])) return;
        const known = (windows[kind].get(`${rule} ${seconds}`)?.times || []).filter((t) => t > now() - seconds);
        const times = [...known.slice(Math.max(0, known.length - used[i])), ...Array(Math.max(0, used[i] - known.length)).fill(now())];
        windows[kind].set(`${rule} ${seconds}`, { ours: Math.max(1, Math.floor(most * SHARE)), seconds, times });
      });
    }
  };

  const delay = (kind) => Math.max(0, ...[...windows[kind].values()].map(({ ours, seconds, times }) => {
    const live = times.filter((t) => t > now() - seconds);
    return live.length < ours ? 0 : live[live.length - ours] + seconds + 1 - now();
  }));

  const turn = async (kind) => {
    for (;;) {
      if (state.stopped) stop(state.stopped);
      const left = Math.max(delay(kind), kind === "search" ? state.next - now() : 0);
      if (left <= 0) return;
      if (left > MAX_WAIT) stop(`a limit of hours is used up to our share, room in ${Math.ceil(left / 60)} min`);
      state.wait = now() + left;
      await wait(Math.min(left, 5) * 1000); // in short steps, so that "stop" is heard
    }
  };

  const call = async (kind, url, body) => {
    await turn(kind);
    const sent = now();
    if (kind === "search") {
      state.next = sent + GAP;
      state.times.push(sent);
    }
    for (const w of windows[kind].values()) w.times.push(sent);
    const answer = await fetch(url, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    learn(kind, answer.headers);
    if (answer.status === 400 && body) state.rejected = body.query; // the fault of this search alone: the check goes on after its item
    if (!answer.ok) stop(`HTTP ${answer.status} from the trade site: ${(await answer.text()).slice(0, 200)}`, +answer.headers.get("retry-after") || 0);
    if (!/account/i.test(answer.headers.get("x-rate-limit-rules") || "")) stop("not logged in to the trade site");
    return answer.json();
  };

  const search = async (query) => {
    const key = JSON.stringify(query);
    if (!seen.has(key)) {
      const league = encodeURIComponent(JOB.league);
      const { id, total, result } = await call("search", `/api/trade2/search/poe2/${league}`, { query, sort: { price: "asc" } });
      const ids = (result || []).slice(0, 10).join(",");
      const lots = ids ? (await call("fetch", `/api/trade2/fetch/${ids}?query=${id}&realm=poe2`)).result.filter(Boolean) : [];
      state.found.push({ query, id, total, lots: lots.map(({ id, item, listing: { price, fee, indexed } }) => ({ id, item, listing: { price, fee, indexed } })) });
      seen.set(key, total);
    }
    return seen.get(key);
  };

  const save = () => {
    const a = document.createElement("a");
    const { found, times, stopped, rejected, retry } = state;
    a.href = URL.createObjectURL(new Blob([JSON.stringify({ found, times, stopped, rejected, until: retry && now() + retry })], { type: "application/json" }));
    a.download = "sell-search.json";
    document.body.appendChild(a); a.click(); a.remove();
  };

  const run = async (lock) => {
    try {
      if (!lock) stop("another tab is running a check");
      for (const { enough, query, more } of JOB.items) {
        for (const change of [{}, ...more]) {
          if (await search({ ...query, ...change }) >= enough) break; // enough lots: the looser searches are not needed
        }
        state.items++;
      }
      state.stopped = "done";
    } catch (e) {
      state.stopped = e.message || String(e);
      state.retry = e.retry || 0;
    }
    if (state.found.length || state.rejected) save();
  };

  window.sellSearch = (order) => {
    if (order === "stop") state.stopped ||= "stopped by hand";
    const { items, found, stopped, wait } = state;
    return { items: `${items} of ${JOB.items.length}`, searches: found.length, stopped, ...(!stopped && wait > now() && { pause_s: Math.ceil(wait - now()) }) };
  };
  if (navigator.locks) navigator.locks.request("sell-search", { ifAvailable: true }, run);
  else run(true);
  return window.sellSearch();
})()
