#!/usr/bin/env node
/**
 * Node 侧的解析入口：Python 通过子进程调用，stdin/stdout 走 JSON。
 *
 * 入参（stdin）：{ parser_key, html, url }
 * 出参（stdout）：{ items: [...] } 或 { error: "..." }（错误时退出码 1）
 */

import { getParser } from "./src/index.js";

function readStdin() {
  return new Promise((resolve, reject) => {
    const chunks = [];
    process.stdin.on("data", (c) => chunks.push(c));
    process.stdin.on("end", () => resolve(Buffer.concat(chunks).toString("utf8")));
    process.stdin.on("error", reject);
  });
}

const raw = await readStdin();
let payload;
try {
  payload = JSON.parse(raw);
} catch (err) {
  process.stderr.write(`invalid json: ${err.message}`);
  process.exit(1);
}

const parser = getParser(payload.parser_key);
if (!parser) {
  process.stdout.write(JSON.stringify({ error: `unknown parser: ${payload.parser_key}` }));
  process.exit(1);
}

try {
  const items = parser(payload.html ?? "", payload.url ?? "");
  process.stdout.write(JSON.stringify({ items }));
} catch (err) {
  process.stdout.write(JSON.stringify({ error: String(err && err.message ? err.message : err) }));
  process.exit(1);
}
