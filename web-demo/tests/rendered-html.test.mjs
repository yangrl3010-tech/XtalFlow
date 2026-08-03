import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import test from "node:test";

async function render() {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}`);
  const { default: worker } = await import(workerUrl.href);

  return worker.fetch(
    new Request("http://localhost/", {
      headers: { accept: "text/html" },
    }),
    {
      ASSETS: {
        fetch: async () => new Response("Not found", { status: 404 }),
      },
    },
    {
      waitUntil() {},
      passThroughOnException() {},
    },
  );
}

test("server-renders the public XtalFlow demo", async () => {
  const response = await render();
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") ?? "", /^text\/html\b/i);

  const html = await response.text();
  assert.match(html, /<title>XtalFlow · 研发决策与知识治理中枢<\/title>/i);
  assert.match(html, /把讨论变成可执行的实验决策/);
  assert.match(html, /候选化合物合成条件筛选讨论会/);
  assert.match(html, /生成实验决策包/);
  assert.match(html, /所有数据均为虚构演示数据/);
  assert.doesNotMatch(html, /codex-preview|Building your site|Starter Project/);
});

test("contains a complete client-side demo workflow and no API dependency", async () => {
  const [page, layout, packageJson] = await Promise.all([
    readFile(new URL("../app/page.tsx", import.meta.url), "utf8"),
    readFile(new URL("../app/layout.tsx", import.meta.url), "utf8"),
    readFile(new URL("../package.json", import.meta.url), "utf8"),
  ]);

  for (const state of [
    "draft",
    "needs_review",
    "approved",
    "queued",
    "running",
    "partial_failed",
  ]) {
    assert.match(page, new RegExp(state));
  }
  assert.match(page, /C05/);
  assert.match(page, /分析信号不足/);
  assert.match(page, /mobileDisclaimer/);
  assert.match(page, /aria-current/);
  assert.match(page, /\["temp-a", "temp-b"\]/);
  assert.doesNotMatch(page, /fetch\s*\(|\/api\//);
  assert.match(layout, /lang="zh-CN"/);
  assert.doesNotMatch(packageJson, /react-loading-skeleton/);

  await assert.rejects(access(new URL("../app/_sites-preview", import.meta.url)));
  await access(new URL("../.openai/hosting.json", import.meta.url));
});

test("exports the server-rendered shell as a static Pages entry", async () => {
  const { execFile } = await import("node:child_process");
  const { promisify } = await import("node:util");
  await promisify(execFile)(process.execPath, ["scripts/export-github-pages.mjs"], {
    cwd: new URL("..", import.meta.url),
  });
  const html = await readFile(new URL("../dist/client/index.html", import.meta.url), "utf8");
  assert.match(html, /XtalFlow/);
  assert.match(html, /生成实验决策包/);
});
