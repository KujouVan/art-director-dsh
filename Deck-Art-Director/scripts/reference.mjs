import path from "node:path";
import { withBrowser } from "./edge.mjs";
import { sampleHTML } from "./frames.mjs";
const [input, out, options] = process.argv.slice(2);
const result = await withBrowser(path.dirname(input), (cdp, origin) =>
  sampleHTML(cdp, origin, path.basename(input), out, JSON.parse(options)),
);
console.log(JSON.stringify(result));
