#!/usr/bin/env python3
"""Build index.html: one card per riff, read live from GitHub (description, latest release, website, README picture).

The list and order live in riffs.json. A public repo of OWNER with the topic in riffs.json ("solidcraft-riff") that the
list does not name yet is added under "New", so a new riff only needs the topic. Run hourly by .github/workflows/pages.yml.
"""
import datetime, html, json, os, re, sys, urllib.request, urllib.error

OWNER = "raykholo"
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def get(path):
    req = urllib.request.Request(API + path, headers={"Accept": "application/vnd.github+json", "User-Agent": "riffs-page"})
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def readme_image(repo, branch):
    """The README's first picture that is not a build badge, as an absolute URL."""
    rd = get(f"/repos/{OWNER}/{repo}/readme")
    if not rd:
        return None, None
    import base64
    text = base64.b64decode(rd.get("content") or "").decode("utf-8", "replace")
    for m in re.finditer(r'!\[([^\]]*)\]\(([^)\s]+)[^)]*\)|<img[^>]*?src="([^"]+)"[^>]*?(?:alt="([^"]*)")?', text):
        alt, src = (m.group(1), m.group(2)) if m.group(2) else (m.group(4) or "", m.group(3))
        if re.search(r"badge|shields\.io|/actions/workflows/", src):
            continue
        if not re.match(r"https?://", src):
            src = f"https://raw.githubusercontent.com/{OWNER}/{repo}/{branch}/{src.lstrip('./')}"
        return src, alt
    return None, None


def card(entry):
    repo = entry["repo"]
    meta = get(f"/repos/{OWNER}/{repo}")
    if not meta or meta.get("private"):
        print(f"skipped {repo}: not a public repo", file=sys.stderr)
        return None
    rel = get(f"/repos/{OWNER}/{repo}/releases/latest")
    pages = get(f"/repos/{OWNER}/{repo}/pages")
    img, alt = (entry.get("image"), entry.get("image_alt")) if entry.get("image") else readme_image(repo, meta["default_branch"])
    name = entry.get("name") or pretty(repo)
    web = entry.get("web") or (pages or {}).get("html_url") or (meta.get("homepage") if (meta.get("homepage") or "").startswith("http") else None)
    return {
        "repo": repo, "name": name, "desc": entry.get("tagline") or meta.get("description") or "",
        "source": meta["html_url"], "web": web, "web_label": entry.get("web_label") or "Website",
        "release": rel and {"tag": rel["tag_name"], "date": rel["published_at"][:10], "url": rel["html_url"]},
        "changed": meta["pushed_at"][:10], "img": img, "alt": alt or name,
        "install": entry.get("install") or [], "after": entry.get("after") or "",
    }


NAMES = {"solidcraft98": "SolidCraft 98", "solidcraft2000": "SolidCraft 2000", "solidcraft-xp": "SolidCraft XP",
         "solidcraft64": "SolidCraft 64", "solidcraft3000": "SolidCraft 3000", "solidcat": "SolidCat",
         "sc-cat": "SolidCat plugin", "sc-digital-rain": "Digital Rain theme", "sc-cat-tree": "Cat Tree navigator",
         "sc-dreidel": "Dreidel navigator", "sc-view-cube": "View Cube navigator"}


def pretty(repo):
    return NAMES.get(repo) or repo.replace("sc-", "").replace("-", " ").title()


def render(cfg, sections, built):
    e = html.escape
    out = []
    for sec in sections:
        if not sec["cards"]:
            continue
        out.append(f'<section><h2>{e(sec["name"])}</h2><div class="grid">')
        for c in sec["cards"]:
            pic = (f'<a class="pic" href="{e(c["web"] or c["source"])}"><img loading="lazy" src="{e(c["img"])}" alt="{e(c["alt"])}"></a>'
                   if c["img"] else f'<a class="pic none" href="{e(c["web"] or c["source"])}"><span>{e(c["name"])}</span></a>')
            btns = []
            if c["web"]:
                btns.append(f'<a class="btn primary" href="{e(c["web"])}">{e(c["web_label"])}</a>')
            if c["release"]:
                btns.append(f'<a class="btn{"" if c["web"] else " primary"}" href="{e(c["release"]["url"])}">Download {e(c["release"]["tag"])}</a>')
            btns.append(f'<a class="btn" href="{e(c["source"])}">Source</a>')
            when = (f'Latest release {e(c["release"]["tag"])}, {e(c["release"]["date"])}' if c["release"] else "") + \
                   (" · " if c["release"] else "") + f'last change {e(c["changed"])}'
            inst = "".join(f'<div class="inst"><span>{e(i["label"])}</span><code>{e(i["cmd"])}</code>'
                           f'<button type="button" class="copy" aria-label="Copy the {e(i["label"])} command">Copy</button></div>'
                           for i in c["install"]) + (f'<p class="after">{e(c["after"])}</p>' if c["after"] else "")
            out.append(f'<article>{pic}<div class="body"><h3>{e(c["name"])}</h3><p>{e(c["desc"])}</p>{inst}'
                       f'<p class="when">{when}</p><div class="btns">{"".join(btns)}</div></div></article>')
        out.append("</div></section>")
    links = " · ".join(f'<a href="{e(l["url"])}">{e(l["label"])}</a>' for l in cfg.get("links", []))
    tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html"), encoding="utf-8").read()
    return (tpl.replace("{{TITLE}}", e(cfg["title"])).replace("{{INTRO}}", e(cfg["intro"]))
               .replace("{{SECTIONS}}", "\n".join(out)).replace("{{LINKS}}", links)
               .replace("{{FOOTER}}", e(cfg["footer"])).replace("{{BUILT}}", e(built)))


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    cfg = json.load(open(os.path.join(here, "riffs.json"), encoding="utf-8"))
    listed = {r["repo"] for s in cfg["sections"] for r in s["repos"]}
    found = get(f"/search/repositories?q=user:{OWNER}+topic:{cfg['topic']}&per_page=100") or {"items": []}
    extra = [{"repo": i["name"]} for i in found["items"] if i["name"] not in listed and not i.get("private")]
    secs = cfg["sections"] + ([{"name": "New", "repos": extra}] if extra else [])
    sections = [{"name": s["name"], "cards": [c for c in (card(r) for r in s["repos"]) if c]} for s in secs]
    built = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    os.makedirs(os.path.join(here, "_site"), exist_ok=True)
    with open(os.path.join(here, "_site", "index.html"), "w", encoding="utf-8") as f:
        f.write(render(cfg, sections, built))
    cards = [c for s in sections for c in s["cards"]]
    try:
        import card as social
        social.make(cards, cfg["title"], f"{len(cards)} parodies and add-ons", os.path.join(here, "_site", "og.png"))
    except Exception as err:   # the page still publishes without its card
        print(f"social card not made: {err}", file=sys.stderr)
    print(f"built {sum(len(s['cards']) for s in sections)} cards")


if __name__ == "__main__":
    main()
