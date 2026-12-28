// Run on a Mobalytics PoE2 build page (preview_evaluate, or the browser console): downloads the page's own data as
// mobalytics-<build>.json. Then: raw/mobalytics/<guide.raw of build.json> and py scripts/extract_build.py <build>
(() => {
  const data = window.__PRELOADED_STATE__?.poe2State?.apollo;
  if (!data) return { error: "no build data here: open the build page itself and reload it. Now at " + location.href };
  const slug = location.pathname.split("/").filter(Boolean).pop();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(data)], { type: "application/json" }));
  a.download = `mobalytics-${slug}.json`;
  document.body.appendChild(a); a.click(); a.remove();
  const doc = Object.values(data.graphqlV2?.queries?.[1]?.state?.data?.[0]?.game?.documents || {}).find((d) => d?.data)?.data;
  const names = doc?.content?.find((c) => c.__typename === "NgfDocumentCmWidgetContentVariantsV1")?.data?.childrenVariants;
  return { ok: !!doc, file: a.download, updated: doc?.updatedAt, variants: names?.map((v) => v.title) };
})()
