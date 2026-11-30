const fs = require("fs");
const path = require("path");
const katex = require(path.resolve(__dirname, "../web/static/vendor/katex/katex.min.js"));

const file = process.argv[2];
const data = JSON.parse(fs.readFileSync(file, "utf8"));

const CODE_OR_MATH = new RegExp(
  [
    "(```[\\s\\S]*?```|~~~[\\s\\S]*?~~~|`[^`\\n]*`)",
    "(\\$\\$[\\s\\S]+?\\$\\$" +
      "|\\\\\\[[\\s\\S]+?\\\\\\]" +
      "|\\\\\\([\\s\\S]+?\\\\\\)" +
      "|(?<!\\\\)\\$(?!\\s)(?=[^$\\n]*[\\\\^_{}=+*/<>-])" +
      "(?:\\\\.|[^$\\\\\\n])+?\\s\\$" +
      "|(?<!\\\\)\\$(?!\\s)(?:\\\\.|[^$\\\\\\n])+?(?<!\\s)\\$)",
  ].join("|"),
  "g",
);

const errors = [];
for (const item of data) {
  const text = String(item.text || "");
  const scanner = new RegExp(CODE_OR_MATH.source, "g");
  let match;
  while ((match = scanner.exec(text))) {
    const code = match[1];
    const math = match[2];
    if (code || !math) continue;
    let body = math;
    if (body.startsWith("$$")) body = body.slice(2, -2);
    else if (body.startsWith("\\[")) body = body.slice(2, -2);
    else if (body.startsWith("\\(")) body = body.slice(2, -2);
    else body = body.slice(1, -1);
    const html = katex.renderToString(
      body.replace(/\\lim(?![a-zA-Z])(?!\\limits)/g, "\\lim\\limits"),
      { throwOnError: false, strict: "ignore" },
    );
    if (html.includes("katex-error")) {
      errors.push({ id: item.id, body: body.slice(0, 200) });
    }
  }
}

console.log("checked", data.length, "katex errors", errors.length);
for (const error of errors.slice(0, 30)) {
  console.log(JSON.stringify(error));
}
process.exit(errors.length ? 1 : 0);
