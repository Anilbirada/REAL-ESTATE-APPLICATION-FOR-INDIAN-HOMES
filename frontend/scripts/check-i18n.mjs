import fs from "node:fs";
import path from "node:path";

const LOCALES_DIR = path.resolve(process.cwd(), "src/i18n/locales");
const LOCALES = ["en-IN", "kn-IN", "hi-IN"];
const NAMESPACES = [
  "common.json",
  "homepage.json",
  "authentication.json",
  "properties.json",
  "dashboard.json",
  "admin.json",
  "rental.json",
  "validation.json",
];

function flatten(obj, prefix = "") {
  const out = {};
  for (const [k, v] of Object.entries(obj)) {
    const full = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === "object" && !Array.isArray(v)) {
      Object.assign(out, flatten(v, full));
    } else {
      out[full] = v;
    }
  }
  return out;
}

const maps = {};
let failed = false;

for (const locale of LOCALES) {
  maps[locale] = {};
  for (const ns of NAMESPACES) {
    const filePath = path.join(LOCALES_DIR, locale, ns);
    if (!fs.existsSync(filePath)) {
      console.error(`MISSING FILE: ${filePath}`);
      failed = true;
      continue;
    }
    const raw = fs.readFileSync(filePath, "utf8");
    const parsed = JSON.parse(raw);
    const nsName = ns.replace(".json", "");
    Object.assign(maps[locale], flatten(parsed, nsName));
  }
}

const baseKeys = Object.keys(maps["en-IN"]).sort();
console.log(`Total base keys (en-IN): ${baseKeys.length}`);

for (const locale of LOCALES) {
  const locKeys = Object.keys(maps[locale]);
  const missing = baseKeys.filter((k) => !(k in maps[locale]));
  const extra = locKeys.filter((k) => !(k in maps["en-IN"]));
  const empty = baseKeys.filter((k) => typeof maps[locale][k] !== "string" || !maps[locale][k].trim());
  const coverage = (((baseKeys.length - missing.length - empty.length) / baseKeys.length) * 100).toFixed(1);
  console.log(
    `${locale}: ${locKeys.length} keys | coverage=${coverage}% | missing=${missing.length} | extra=${extra.length} | empty=${empty.length}`
  );
  if (missing.length || extra.length || empty.length) {
    if (missing.length) console.error(`  Missing in ${locale}:`, missing);
    if (extra.length) console.error(`  Extra in ${locale}:`, extra);
    if (empty.length) console.error(`  Empty in ${locale}:`, empty);
    failed = true;
  }
}

if (failed) {
  process.exit(1);
}
console.log("ALL TRANSLATION DICTIONARIES 100% COMPLETE & VERIFIED!");
