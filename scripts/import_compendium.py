#!/usr/bin/env python3
"""Import the Maths, CS & AI Compendium (henryndubuaku) into this Jekyll site.

This version emits real posts under ``_posts/`` with ``categories: [<chapter>]``
and a ``permalink`` rooted at ``/awesome-notes/<chapter>/<post>/``. A landing
page is rendered at ``awesome-notes/index.html`` and one chapter page per
chapter is written to ``awesome-notes/<chapter>/index.html``.
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT
SOURCE_ROOT = Path("/Users/resplendid/WebstormProjects/maths-cs-ai-compendium")
SOURCE_IMAGES = SOURCE_ROOT / "images"

# (chapter_dir_glob, chapter_slug, course_code, course_title, course_index_label)
CHAPTERS = [
    ("chapter 01*: vectors",          "vectors",       "01 · Vectors"),
    ("chapter 02*: matrices",         "matrices",      "02 · Matrices"),
    ("chapter 03*: calculus",         "calculus",      "03 · Calculus"),
    ("chapter 04*: statistics",       "statistics",    "04 · Statistics"),
    ("chapter 05*: probability",      "probability",   "05 · Probability"),
    ("chapter 06*: machine learning", "machine-learning","06 · Machine Learning"),
    ("chapter 07*: computational*",   "nlp",           "07 · Computational Linguistics"),
    ("chapter 08*: computer vision",  "computer-vision","08 · Computer Vision"),
    ("chapter 09*: audio*",           "audio-speech",  "09 · Audio & Speech"),
    ("chapter 10*: multimodal*",      "multimodal",    "10 · Multimodal Learning"),
    ("chapter 11*: autonomous*",      "autonomous",    "11 · Autonomous Systems"),
    ("chapter 12*: graph neural*",    "gnn",           "12 · Graph Neural Networks"),
    ("chapter 13*: computing*",       "cs-os",         "13 · Computing & OS"),
    ("chapter 14*: data structures*", "dsa",           "14 · Data Structures & Algorithms"),
    ("chapter 15*: production*",      "production-swe","15 · Production Software Engineering"),
    ("chapter 16*: SIMD*",            "simd-gpu",      "16 · SIMD & GPU Programming"),
    ("chapter 17*: AI inference",     "ai-inference",  "17 · AI Inference"),
    ("chapter 18*: ML systems*",      "ml-systems",    "18 · ML Systems Design"),
    ("chapter 19*: applied AI",       "applied-ai",    "19 · Applied AI"),
    ("chapter 20*: bleeding edge AI", "bleeding-edge", "20 · Bleeding Edge AI"),
]

# Stagger post dates so prev/next ordering within chapters is stable.
DEFAULT_DATES = [
    "2026-07-14 09:00:00 +0800",
    "2026-07-14 09:30:00 +0800",
    "2026-07-14 10:00:00 +0800",
    "2026-07-14 10:30:00 +0800",
    "2026-07-14 11:00:00 +0800",
    "2026-07-14 11:30:00 +0800",
    "2026-07-14 12:00:00 +0800",
    "2026-07-14 12:30:00 +0800",
]

IMG_MD_PATTERN = re.compile(r"!\[[^\]]*\]\(\.\.?/images/[^)\s]+\)")


def find_chapter_dir(glob: str) -> Path:
    matches = sorted(SOURCE_ROOT.glob(glob))
    if not matches:
        raise FileNotFoundError(f"No chapter matches {glob!r}")
    matches.sort(key=lambda p: p.name)
    return matches[0]


def slugify_filename(stem: str) -> str:
    s = stem.lower()
    s = re.sub(r"\.", " ", s)
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def slugify_anchor(text: str, used: set[str]) -> str:
    base = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    base = re.sub(r"\s+", "-", base)[:80] or "section"
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    used.add(candidate)
    return candidate


def title_from_filename(stem: str) -> str:
    s = re.sub(r"^\d+\.\s*", "", stem)
    return s.strip().title()


def escape_liquid_in_code_blocks(body: str) -> str:
    lines = body.splitlines()
    in_fence = False
    out: list[str] = []
    for line in lines:
        stripped = line.lstrip()
        if not in_fence and stripped.startswith("```"):
            in_fence = True
            out.append(line)
            continue
        if in_fence and stripped.startswith("```"):
            in_fence = False
            out.append(line)
            continue
        if in_fence:
            line = line.replace("{{", "&#123;&#123;").replace("}}", "&#125;&#125;")
            line = line.replace("{%", "&#123;%").replace("%}", "%&#125;")
        out.append(line)
    return "\n".join(out)


def escape_underscores_in_math(body: str) -> str:
    pattern = re.compile(r"(\$\$[^$]*?\$\$|\$[^$\n]*?\$)", re.DOTALL)

    def repl(match: re.Match[str]) -> str:
        s = match.group(1)
        if s.startswith("$$"):
            prefix, body_, suffix = "$$", s[2:-2], "$$"
        else:
            prefix, body_, suffix = "$", s[1:-1], "$"
        body_ = re.sub(r"(?<!\\)_", r"\\_", body_)
        return prefix + body_ + suffix

    return pattern.sub(repl, body)


def normalize_body(body: str) -> str:
    """Drop the leading h1 title and any italic byline paragraph that follows."""
    lines = body.splitlines()
    out: list[str] = []
    i = 0
    skipped = False
    while i < len(lines):
        line = lines[i]
        if not skipped and re.match(r"^#\s+\S", line):
            skipped = True
            i += 1
            while i < len(lines):
                nxt = lines[i].strip()
                if nxt == "":
                    i += 1
                    continue
                if nxt.startswith("*") and nxt.endswith("*") and not nxt.startswith("**"):
                    i += 1
                    continue
                break
            continue
        out.append(line)
        i += 1
    return "\n".join(out)


def rewrite_image_paths(body: str, chapter: str) -> str:
    target_re = re.compile(r"\((\.\.?/images/[^\s)\"']+)(\s+\"[^\"]*\")?\)")

    def repl(m: re.Match[str]) -> str:
        path = m.group(1)
        title = m.group(2) or ""
        if path.startswith("../images/") or path.startswith("./images/"):
            fname = path.split("images/", 1)[1]
            new_path = f"{{{{ '/assets/awesome-notes/{chapter}/images/{fname}' | relative_url }}}}"
            return f"({new_path}{title})"
        return m.group(0)

    return target_re.sub(repl, body)


def build_toc(body: str) -> tuple[str, list[dict]]:
    used: set[str] = set()
    entries: list[dict] = []
    out_lines: list[str] = []
    lines = body.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(#{2,4})\s+(.+?)\s*$", line)
        if m and i + 1 < len(lines) and lines[i + 1].strip() == "{:":
            out_lines.append(line)
            i += 1
            anchor_m = re.match(r"\{:\s*#([\w-]+)\s*\}", lines[i])
            if anchor_m:
                used.add(anchor_m.group(1))
            out_lines.append(lines[i])
            i += 1
            continue
        if m:
            level = len(m.group(1))
            text = m.group(2).strip()
            if level in (2, 3):
                anchor = slugify_anchor(text, used)
                out_lines.append(line)
                if i + 1 < len(lines) and lines[i + 1].strip():
                    out_lines.append(f"{{: #{anchor} }}")
                else:
                    out_lines.append("")
                    out_lines.append(f"{{: #{anchor} }}")
                if level == 2:
                    entries.append({"id": anchor, "label": text})
                i += 1
                continue
        out_lines.append(line)
        i += 1
    return "\n".join(out_lines), entries


def extract_title(body: str, fallback: str = "") -> tuple[str, str]:
    lines = body.splitlines()
    title = ""
    i = 0
    while i < len(lines) and lines[i].strip() == "":
        i += 1
    if i < len(lines):
        m = re.match(r"^#\s+(.+?)\s*$", lines[i])
        if m:
            title = m.group(1).strip()
            i += 1
            while i < len(lines):
                nxt = lines[i].strip()
                if nxt == "":
                    i += 1
                    continue
                if nxt.startswith("*") and nxt.endswith("*") and not nxt.startswith("**"):
                    i += 1
                    continue
                break
    body2 = "\n".join(lines[i:])
    if not title:
        title = fallback
    return title, body2


def copy_used_images(body: str, chapter: str) -> set[str]:
    target_dir = SITE / "assets" / "awesome-notes" / chapter / "images"
    target_dir.mkdir(parents=True, exist_ok=True)
    referenced: set[str] = set()
    for m in re.finditer(r"\((\.\.?/images/([^\s)\"']+))", body):
        referenced.add(m.group(2))
    copied: set[str] = set()
    for fname in referenced:
        src = SOURCE_IMAGES / fname
        if not src.is_file():
            continue
        dst = target_dir / fname
        if not dst.exists():
            shutil.copy2(src, dst)
        copied.add(fname)
    return copied


def write_post(
    chapter_slug: str,
    course_title: str,
    course_label: str,
    md_path: Path,
    date: str,
) -> dict:
    raw = md_path.read_text(encoding="utf-8")
    body = raw
    fm_match = re.match(r"\A---\n(.*?)\n---\n", raw, re.DOTALL)
    if fm_match:
        body = raw[fm_match.end():]

    title, body = extract_title(body, fallback=title_from_filename(md_path.stem))
    body = normalize_body(body)
    body = escape_liquid_in_code_blocks(body)
    body = escape_underscores_in_math(body)

    used_images = copy_used_images(body, chapter_slug)
    body = rewrite_image_paths(body, chapter_slug)
    body, toc_entries = build_toc(body)

    post_slug = slugify_filename(md_path.stem)
    permalink = f"/categories/awesome-notes/{chapter_slug}/{post_slug}/"

    safe_title = title.replace('"', '\\"')

    fm_lines = [
        "---",
        'layout: "post"',
        f'title: "{safe_title}"',
        f'date: "{date}"',
        'categories: ["awesome-notes"]',
        f'tags: ["{chapter_slug}", "compendium"]',
        f'permalink: "{permalink}"',
        f'description: "{course_title} — {title}"',
        "math: true",
    ]
    if toc_entries:
        fm_lines.append("toc:")
        for entry in toc_entries:
            fm_lines.append(f'  - id: {entry["id"]}')
            fm_lines.append(f'    label: "{entry["label"].replace(chr(34), " ")}"')
    fm_lines.append("---")
    fm_lines.append("")

    out_path = SITE / "_posts" / f"{date[:10]}-{chapter_slug}-{post_slug}.md"
    out_path.write_text("\n".join(fm_lines) + body + "\n", encoding="utf-8")

    return {
        "title": title,
        "post_slug": post_slug,
        "permalink": permalink,
        "toc": toc_entries,
        "images": sorted(used_images),
        "src": str(md_path.relative_to(SOURCE_ROOT)),
    }


def write_chapter_page(chapter_slug: str, course_label: str, posts: list[dict]) -> Path:
    number, _, name = course_label.partition("·")
    number = number.strip()
    name = name.strip()
    display = f"{number} · {name}" if name else course_label
    target = SITE / "categories" / "awesome-notes" / chapter_slug / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    fm = [
        "---",
        "layout: default",
        'nav: categories',
        f'title: "{display}"',
        f'chapter_slug: "{chapter_slug}"',
        f'description: "{display} chapter index for the compendium."',
        'permalink: "/categories/awesome-notes/{0}/"'.format(chapter_slug),
        "---",
        '<article class="px-1">',
        f'  <h1 class="dynamic-title">{display}</h1>',
        '  <div class="content">',
        '    <ul class="note-chapter-list">',
    ]
    for post in posts:
        title = post["title"].replace('"', "&quot;") or "(untitled)"
        fm.append("      <li>")
        fm.append(f'        <a class="note-chapter-title" href="{{{{ \'{post["permalink"]}\' | relative_url }}}}">{title}</a>')
        fm.append("      </li>")
    fm.append("    </ul>")
    fm.append("  </div>")
    fm.append("</article>")
    target.write_text("\n".join(fm) + "\n", encoding="utf-8")
    return target


def write_awesome_notes_index(chapters: list[dict]) -> Path:
    target = SITE / "categories" / "awesome-notes" / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    fm = [
        "---",
        "layout: default",
        'nav: categories',
        'title: "Awesome Notes"',
        'description: "All 20 chapters of the Maths, CS & AI Compendium."',
        'permalink: "/categories/awesome-notes/"',
        "---",
        '<article class="px-1">',
        '  <h1 class="dynamic-title">Awesome Notes</h1>',
        '  <div class="content">',
        '    <p>The Maths, CS &amp; AI Compendium, organised by chapter. Each card opens to the chapter\'s posts.</p>',
        '    <ul class="note-chapter-list">',
    ]
    for chapter in chapters:
        label = chapter["course_label"]
        slug = chapter["slug"]
        number, _, name = label.partition("·")
        number = number.strip()
        name = name.strip()
        fm.append("      <li>")
        fm.append(f'        <span class="note-chapter-number">{number}</span>')
        fm.append(f'        <a class="note-chapter-title" href="{{{{ \'/categories/awesome-notes/{slug}/\' | relative_url }}}}">{name}</a>')
        fm.append("      </li>")
    fm.append("    </ul>")
    fm.append("  </div>")
    fm.append("</article>")
    target.write_text("\n".join(fm) + "\n", encoding="utf-8")
    return target


def main() -> int:
    summary: list[dict] = []
    for glob, subject, course_label in CHAPTERS:
        chapter_dir = find_chapter_dir(glob)
        md_files = sorted(chapter_dir.glob("*.md"))
        if not md_files:
            print(f"[skip] {chapter_dir}: no md files")
            continue
        posts: list[dict] = []
        for idx, md in enumerate(md_files):
            date = DEFAULT_DATES[min(idx, len(DEFAULT_DATES) - 1)]
            _num, _, course_name = course_label.partition("·")
            course_name = course_name.strip()
            result = write_post(subject, course_name, course_name, md, date)
            posts.append(result)
            print(f"[ok]   {subject}/{result['post_slug']}.md  ←  {md.relative_to(SOURCE_ROOT)}")
        idx_path = write_chapter_page(subject, course_label, posts)
        print(f"[chap] {idx_path.relative_to(SITE)}")
        summary.append({"slug": subject, "course_label": course_label, "posts": posts})

    landing = write_awesome_notes_index(summary)
    print(f"[idx]  {landing.relative_to(SITE)}")
    print("\nSummary:")
    for item in summary:
        print(f"  {item['course_label']} ({item['slug']}): {len(item['posts'])} posts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
