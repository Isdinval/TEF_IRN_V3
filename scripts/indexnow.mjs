// Notifie Bing (et les moteurs IndexNow) des URLs récemment modifiées du sitemap.
// Usage : node scripts/indexnow.mjs [jours=7]      (URLs dont lastmod est récent)
//         node scripts/indexnow.mjs --urls <url> [<url> ...]
// Une réponse 200/202 = notification acceptée, pas indexation garantie.
const HOST = 'llamakusi.com';
const KEY = '9d1d5cf2deeb0a32bc70b8fc531c82ba';
const BASE = `https://${HOST}`;

const args = process.argv.slice(2);
let urls;
if (args[0] === '--urls') {
  urls = args.slice(1);
} else {
  const days = Number(args[0] ?? 7);
  const since = Date.now() - days * 86400000;
  const xml = await (await fetch(`${BASE}/sitemap.xml`)).text();
  urls = [...xml.matchAll(/<url>([\s\S]*?)<\/url>/g)]
    .map((m) => ({
      loc: m[1].match(/<loc>(.*?)<\/loc>/)?.[1],
      mod: m[1].match(/<lastmod>(.*?)<\/lastmod>/)?.[1],
    }))
    .filter((u) => u.loc && u.mod && new Date(u.mod).getTime() >= since)
    .map((u) => u.loc);
}

if (!urls.length) {
  console.log('Aucune URL à envoyer.');
  process.exit(0);
}

const res = await fetch('https://api.indexnow.org/indexnow', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json; charset=utf-8' },
  body: JSON.stringify({ host: HOST, key: KEY, keyLocation: `${BASE}/${KEY}.txt`, urlList: urls.slice(0, 10000) }),
});
console.log(`${urls.length} URL(s) envoyée(s) -> HTTP ${res.status}`);
