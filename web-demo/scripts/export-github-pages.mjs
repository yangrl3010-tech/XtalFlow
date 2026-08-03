import { writeFile } from "node:fs/promises";

const workerUrl = new URL("../dist/server/index.js", import.meta.url);
workerUrl.searchParams.set("export", `${process.pid}-${Date.now()}`);
const { default: worker } = await import(workerUrl.href);

const response = await worker.fetch(
  new Request("https://yangrl3010-tech.github.io/", {
    headers: { accept: "text/html" },
  }),
  { ASSETS: { fetch: async () => new Response("Not found", { status: 404 }) } },
  { waitUntil() {}, passThroughOnException() {} },
);

if (!response.ok) {
  throw new Error(`Unable to render public demo: ${response.status}`);
}

const publicBase = process.env.PUBLIC_BASE ?? "/";
const html = (await response.text()).replace(
  "https://yangrl3010-tech.github.io/og.png",
  `https://raw.githack.com${publicBase}og.png`,
);
await writeFile(new URL("../dist/client/index.html", import.meta.url), html);
console.log("Exported dist/client/index.html for GitHub Pages");
