from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
sw_path = root / "sw.js"
sw = sw_path.read_text(encoding="utf-8")

# Force existing installed PWAs to install the corrected shell cache.
sw, count = re.subn(r"var CACHE_NAME = 'merdd-lab-shell-v\\d+';", "var CACHE_NAME = 'merdd-lab-shell-v65';", sw, count=1)
assert count == 1, "service-worker cache version was not found"

# Avoid downloading the entire research atlas and large optional libraries during
# service-worker installation. These assets remain network-accessible and are
# cached naturally when a feature actually requests them.
start = sw.index("var CORE_ASSETS = [")
end = sw.index("\n];", start) + 3
block = sw[start:end]
paths = re.findall(r"'([^']+)'", block)
kept = []
for asset in paths:
    if asset.startswith("./data/"):
        continue
    if asset == "./vendor/mathjax-3.2.2/es5/tex-chtml.js":
        continue
    if asset.startswith("./vendor/pdfmake-"):
        continue
    if asset.startswith("./vendor/maplibre-gl-"):
        continue
    if asset in ("./vendor/jsxgraphcore-1.14.3.js", "./vendor/nerdamer-2.0.1.js"):
        continue
    if asset.startswith("./icons/") and (root / asset[2:]).exists() and (root / asset[2:]).stat().st_size > 250_000:
        continue
    kept.append(asset)
lines = ["var CORE_ASSETS = ["]
for i in range(0, len(kept), 4):
    lines.append("  " + ", ".join(repr(x) for x in kept[i:i+4]) + ("," if i + 4 < len(kept) else ""))
lines.append("];")
sw = sw[:start] + "\n".join(lines) + sw[end:]

# MathJax's font manifest can contain many assets; cache fonts only as needed.
old = """    return cache.addAll(CORE_ASSETS.map(function (asset) { return new Request(asset, {cache: 'reload'}); })).then(function () {
      return cache.match(MATHJAX_MANIFEST).then(function (response) {
        if (!response) throw new Error('The local MathJax asset manifest is missing.');
        return response.json();
      }).then(function (assets) {
        if (!Array.isArray(assets)) throw new Error('The local MathJax asset manifest is invalid.');
        return cache.addAll(assets.map(function (asset) { return new Request(asset, {cache: 'reload'}); }));
      });
    }).then(function () { return self.skipWaiting(); });"""
new = """    return cache.addAll(CORE_ASSETS.map(function (asset) { return new Request(asset, {cache: 'reload'}); }))
      .then(function () { return self.skipWaiting(); });"""
assert sw.count(old) == 1, "service-worker install cache block did not match"
sw = sw.replace(old, new, 1)
sw_path.write_text(sw, encoding="utf-8")
print("Patched service-worker cache version and deferred large optional assets")
