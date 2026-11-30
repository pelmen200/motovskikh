#!/usr/bin/env python3
"""Bundles the quiz modules into one classic script, embeds the map,
and patches the game so clicking the Jewish Autonomous Oblast always
counts as a correct answer (like the "every click counts" clone),
while every other region works exactly like the original motovskikh.ru."""
import json, os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)

def rd(p):
    return open(p, encoding="utf-8").read()

def sub(text, old, new, label):
    if old not in text:
        print("PATCH NOT FOUND:", label); sys.exit(1)
    return text.replace(old, new, 1)

engine = rd("js/engine.js")
helpers = rd("js/helpers.js")
classes = rd("js/classes.js")
mp = rd("js/mp.js")

# ---------------- engine patches ----------------
# 1) Load the embedded map instead of the server API
engine = sub(engine,
    'getPromise(paths.getMap,{name:game.name,language:game.lang,room:getRoomName(),workshop:game.isWorkshop()}).then(getMapResolve,getMapReject)',
    'Promise.resolve(window.__EMBEDDED_MAP__).then(getMapResolve,getMapReject)',
    "map load")

# 2) HYBRID: clicking the Jewish Autonomous Oblast always counts as correct
#    (as in the "every click counts" clone), every other region uses the
#    original motovskikh.ru logic (correct only if it matches the question).
#    Implemented by extending isCorrect(); the original if/else in regionUp
#    is kept untouched, so wrong clicks still play "boop", add errors, etc.
engine = sub(engine,
    'function isCorrect(clicked){const name=clicked.data.name;const currentName=game.current.element.data.name;if(currentName===name){return true}',
    'function isCorrect(clicked){const name=clicked.data.name;if(name==="JewishAutonomousOblast"){return true}const currentName=game.current.element.data.name;if(currentName===name){return true}',
    "Jewish AO always correct")

# 2b) Jewish AO works even after it is already found/coloured.
#     Original code ignores clicks on already-coloured regions (early return).
#     Exclude the Jewish AO from that check so it stays clickable forever.
engine = sub(engine,
    'if(colour!==undefined&&colour!==colours.hint||settings.difficulty===difficulties.dzen||settings.metagame===metagames.tv)',
    'if(colour!==undefined&&colour!==colours.hint&&region.data.name!=="JewishAutonomousOblast"||settings.difficulty===difficulties.dzen||settings.metagame===metagames.tv)',
    "Jewish AO works when already coloured")

# 3) Typing modifier: KEPT ORIGINAL (validate the typed answer).
#    Only map clicks on the Jewish AO are special; typing works like motovskikh.ru.
#    (No patch applied here on purpose.)

# 4) Background/water clicks: KEPT ORIGINAL (do nothing).
#    Only clicks on region paths are handled, exactly like motovskikh.ru.
#    (No extra mouseup handler added here on purpose.)

# 5) Relative asset URLs (work from file:// and any static server)
engine = sub(engine, '"/img/tests/canvases/"+map.settings.canvas_path', '"img/tests/canvases/"+map.settings.canvas_path', "canvas prefix")
engine = sub(engine, '`/img/tests/canvases/${game.name}/stickers/${name}.png`', '`img/tests/canvases/${game.name}/stickers/${name}.png`', "stickers")
engine = sub(engine, 'audio.src="/sounds/hymns/"+game.name+".mp3"', 'audio.src="sounds/hymns/"+game.name+".mp3"', "hymn")
engine = sub(engine, '`/${settings.mode}/${game.current.element.data.name}.png`', '`${settings.mode}/${game.current.element.data.name}.png`', "flag img")
engine = sub(engine, '`/${settings.mode}/${regionName}.png`', '`${settings.mode}/${regionName}.png`', "hover flag img")

# ---------------- helpers patch: offline API stub ----------------
helpers = sub(helpers,
    'export function getPromise(addr,params,retry=false){return new Promise((resolve,reject)=>{',
    'export function getPromise(addr,params,retry=false){if(addr.startsWith("/api/")){return Promise.resolve({ok:true,result:{}})}return new Promise((resolve,reject)=>{',
    "api stub")

# ---------------- classes patch: relative sound URLs ----------------
classes = classes.replace('`/sounds/', '`sounds/').replace('audio("/sounds/', 'audio("sounds/')

# ---------------- mp patch: online button -> original site ----------------
mp = sub(mp,
    'export function getRoomHash(name,cb){getPromise("/api/v1/join",{name},true).then(result=>{const hash="#"+result.result;if(cb()){window.open(window.location.pathname+hash,"_blank","noopener,noreferrer");return}window.location.href+=hash;window.location.reload()})}',
    'export function getRoomHash(name,cb){window.open("https://motovskikh.ru/russia/","_blank","noopener,noreferrer")}',
    "online button")

# ---------------- mini-bundler ----------------
MODULES = ["js/declare.js", "js/helpers.js", "js/classes.js", "js/core.js",
           "js/achievements.js", "js/mp.js", "js/tests/globe.js", "js/engine.js"]
src = {"js/engine.js": engine, "js/helpers.js": helpers, "js/classes.js": classes, "js/mp.js": mp}

def normalize(cur, rel):
    return os.path.normpath(os.path.join(os.path.dirname(cur), rel.split("?")[0])).replace(os.sep, "/")

parts = []
for key in MODULES:
    text = src.get(key) or rd(key)
    text = text.replace('"use strict";', '', 1)
    exports = re.findall(r'export\s+(?:const|class|function)\s+([A-Za-z_$][\w$]*)', text)
    def imp(m):
        names, rel = m.group(1), m.group(2)
        return 'const{%s}=__req("%s");' % (names, normalize(key, rel))
    text = re.sub(r'import\s*\{([^}]*)\}\s*from\s*"(\.[^"]+)"', imp, text)
    text = re.sub(r'\bexport\s+(const|class|function)\b', r'\1', text)
    if re.search(r'\bimport\b|\bexport\b', text):
        print("LEFTOVER import/export in", key); sys.exit(1)
    tail = ('Object.assign(__exports,{%s});' % ",".join(exports)) if exports else ''
    parts.append('__def("%s",function(){const __exports={};%s\n%sreturn __exports});' % (key, text, tail))

mapjson = rd("map_russia.json")
bundle = ("/* Offline clone of motovskikh.ru/russia — Jewish AO click always counts as correct, other regions work like the original. */\n"
          "(function(){\n\"use strict\";\n"
          "const __mods={},__cache={};\n"
          "function __def(k,f){__mods[k]=f}\n"
          "function __req(k){if(__cache[k]){return __cache[k]}const e=__mods[k]();__cache[k]=e;return e}\n"
          "window.__EMBEDDED_MAP__=" + mapjson + ";\n"
          + "\n".join(parts) + "\n__req(\"js/engine.js\");\n})();\n")
open("js/bundle.js", "w", encoding="utf-8").write(bundle)
print("bundle.js written:", len(bundle), "bytes")

# ---------------- index.html rewrite ----------------
html = rd("index.html")
# drop Yandex Metrika
html = re.sub(r'<script type="text/javascript" >\s*\(function\(m,e,t,r,i,k,a\).*?</script>\s*', '', html, flags=re.S)
html = re.sub(r'<noscript><div><img src="https://mc\.yandex\.ru/watch[^>]*></div></noscript>\s*', '', html)
# local libs
html = html.replace('https://cdnjs.cloudflare.com/ajax/libs/raphael/2.3.0/raphael.min.js', 'libs/raphael.min.js')
html = html.replace('https://unpkg.com/@panzoom/panzoom@4.5.1/dist/panzoom.min.js', 'libs/panzoom.min.js')
html = html.replace('https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js', 'libs/html2canvas.min.js')
# local font
html = re.sub(r'<link rel="preconnect"[^>]*/>\s*', '', html)
html = html.replace('https://fonts.googleapis.com/css2?family=Golos+Text:wght@400..900&amp;display=swap', 'fonts/golos.css')
# root-relative assets -> relative
for a in ["/css/", "/libs/", "/img/", "/icons/", "/js/", "/sounds/", "/flags/", "/arms/"]:
    html = html.replace('"' + a, '"' + a[1:])
# entry script -> classic bundle
html = html.replace('<script src="js/engine.js?ae11d51ad25db661241b6a44130292e1" type="module"></script>',
                    '<script src="js/bundle.js"></script>')
# navigation links -> original site (pages not part of this clone)
for href, target in [('href="/tests/"', 'href="https://motovskikh.ru/tests/"'),
                     ('href="/tests/lobby/"', 'href="https://motovskikh.ru/tests/lobby/"'),
                     ('href="/en/russia/"', 'href="https://motovskikh.ru/en/russia/"'),
                     ('href="/dazer/"', 'href="https://motovskikh.ru/dazer/"'),
                     ('href="/"', 'href="https://motovskikh.ru/"')]:
    html = html.replace(href, target)
open("index.html", "w", encoding="utf-8").write(html)
print("index.html rewritten")