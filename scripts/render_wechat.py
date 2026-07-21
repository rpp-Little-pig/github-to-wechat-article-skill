#!/usr/bin/env python3
"""Render a self-contained Baoyu-style WeChat article from article.json."""

from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import re
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_THEME = SKILL_DIR / "assets" / "baoyu-style.json"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def inline(text: str) -> str:
    """Render a deliberately small Markdown subset after escaping HTML."""
    value = html.escape(str(text), quote=True)
    value = re.sub(
        r"`([^`]+)`",
        r'<code style="padding:2px 6px;border-radius:5px;background:#F1EDFF;color:#5B43D6;font-family:Consolas,Monaco,monospace;">\1</code>',
        value,
    )
    value = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", value)
    value = re.sub(
        r"\[([^\]]+)\]\((https?://[^)]+)\)",
        r'<a href="\2" target="_blank" style="color:#5B43D6;text-decoration:none;">\1</a>',
        value,
    )
    return value.replace("\n", "<br>")


def image_data_uri(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def render_block(block: dict, base_dir: Path, colors: dict) -> str:
    kind = block.get("type")
    ink = colors["ink"]
    body = colors["body"]
    deck = colors["deck"]
    muted = colors["muted"]
    purple = colors["purple"]
    lavender = colors["lavender"]

    if kind == "lead":
        return f'<p style="margin:18px 0;font-size:17px;line-height:1.95;color:{deck};text-align:justify;word-break:break-word;font-weight:650;">{inline(block["text"])}</p>'
    if kind == "p":
        return f'<p style="margin:14px 0;font-size:16px;line-height:1.95;color:{body};text-align:justify;word-break:break-word;">{inline(block["text"])}</p>'
    if kind == "quote":
        tone = block.get("tone", "purple")
        if tone == "orange":
            bg, border, color = "#FFF4DE", "#F0A43C", "#8D540A"
        else:
            bg, border, color = lavender, purple, "#2E3A50"
        return f'<section style="margin:21px 0;padding:18px 20px;border-left:4px solid {border};background:{bg};border-radius:0 12px 12px 0;"><p style="margin:0;font-size:16px;line-height:1.9;color:{color};font-weight:750;">{inline(block["text"])}</p></section>'
    if kind == "image":
        path = (base_dir / block["path"]).resolve()
        alt = html.escape(block.get("alt", "正文配图"), quote=True)
        return f'<p style="margin:20px 0 28px;padding:0;text-align:center;clear:both;"><img alt="{alt}" src="{image_data_uri(path)}" style="display:block;width:100%;max-width:100%;height:auto;border-radius:12px;box-shadow:0 8px 24px rgba(23,32,51,.08);"></p>'
    if kind == "section":
        number = str(block["number"]).zfill(2)
        label = html.escape(block["label"])
        title = html.escape(block["title"])
        return f'<section style="margin:44px 0 18px;clear:both;"><p style="margin:0 0 8px;font-size:13px;line-height:1.6;color:{purple};font-weight:800;letter-spacing:1px;">{number}｜{label}</p><h2 style="margin:0;text-align:center;font-size:25px;line-height:1.5;color:{ink};font-weight:900;">{title}</h2></section>'
    if kind == "subheading":
        return f'<h3 style="margin:30px 0 12px;font-size:19px;line-height:1.65;color:{ink};font-weight:850;"><span style="color:{purple};font-size:15px;margin-right:7px;">◆</span>{html.escape(block["title"])}</h3>'
    if kind == "list":
        tag = "ol" if block.get("ordered") else "ul"
        items = "".join(f'<li style="margin:8px 0;font-size:16px;line-height:1.85;color:{body};">{inline(item)}</li>' for item in block["items"])
        return f'<{tag} style="margin:14px 0 18px;padding-left:24px;">{items}</{tag}>'
    if kind == "step":
        return f'<section style="margin:18px 0;padding:18px 20px;border:1px solid #E4DED4;border-radius:14px;background:#FFFFFF;"><p style="margin:0 0 8px;font-size:13px;color:{purple};font-weight:850;letter-spacing:.7px;">STEP {html.escape(str(block["number"]).zfill(2))}</p><h3 style="margin:0 0 9px;font-size:19px;line-height:1.55;color:{ink};font-weight:900;">{html.escape(block["title"])}</h3><p style="margin:0;font-size:15px;line-height:1.9;color:{body};">{inline(block["body"])}</p></section>'
    if kind == "code":
        label = html.escape(block.get("label", "复制执行"))
        code = html.escape(block["text"])
        return f'<section style="margin:18px 0 24px;padding:0;border-radius:13px;background:{ink};overflow:hidden;box-shadow:0 8px 22px rgba(23,32,51,.12);"><p style="margin:0;padding:10px 15px;border-bottom:1px solid rgba(255,255,255,.10);font-size:12px;line-height:1.6;color:#A9B5C8;font-weight:700;">{label}</p><pre style="margin:0;padding:17px 18px;white-space:pre-wrap;word-break:break-all;font-family:Consolas,Monaco,monospace;font-size:13px;line-height:1.85;color:#F5F3FF;">{code}</pre></section>'
    raise ValueError(f"Unsupported block type: {kind!r}")


def validate_spec(spec: dict) -> None:
    required = ["title", "subtitle", "blocks"]
    missing = [key for key in required if not spec.get(key)]
    if missing:
        raise ValueError(f"Missing required keys: {', '.join(missing)}")
    sections = [block for block in spec["blocks"] if block.get("type") == "section"]
    if len(sections) != 7:
        raise ValueError(f"Expected exactly 7 section blocks, found {len(sections)}")
    numbers = [str(section.get("number", "")).zfill(2) for section in sections]
    if numbers != [f"{n:02d}" for n in range(1, 8)]:
        raise ValueError(f"Section numbers must be 01–07 in order, found {numbers}")
    if sections[-1].get("label") != "最后总结":
        raise ValueError("The final section label must be 最后总结")
    if any("caption" in block for block in spec["blocks"] if block.get("type") == "image"):
        raise ValueError("Image blocks must not contain caption")


def build_html(spec: dict, base_dir: Path, colors: dict) -> str:
    validate_spec(spec)
    title = spec["title"]
    subtitle = spec["subtitle"]
    tags = spec.get("tags", [])
    meta = spec.get("meta", "")
    cta = spec.get("cta", {})
    cta_url = cta.get("url") or colors["default_cta_url"]
    disclaimer = spec.get("disclaimer", "说明：本文根据项目官方资料整理，实际使用请以最新官方文档为准。")

    tag_html = "".join(
        f'<span style="display:inline-block;margin:0 8px 8px 0;padding:5px 12px;border:1px solid #DCD4FF;border-radius:999px;background:#F4F1FF;color:{colors["purple"]};font-size:14px;font-weight:700;">{html.escape(str(tag))}</span>'
        for tag in tags
    )
    blocks_html = "".join(render_block(block, base_dir, colors) for block in spec["blocks"])
    cta_html = (
        '<section style="margin:30px 0 18px;padding:24px 22px;border:1px solid #E2DDD3;border-radius:16px;background:#FFFFFF;text-align:center;">'
        f'<h2 style="margin:0 0 10px;font-size:25px;line-height:1.5;color:{colors["purple"]};font-weight:900;">{html.escape(cta.get("title", "需要的自取"))}</h2>'
        f'<p style="margin:8px 0 14px;font-size:15px;line-height:1.9;color:#667085;">{inline(cta.get("description", "项目入口、安装资料与后续更新已经整理好，需要的可以直接自取。"))}</p>'
        f'<p style="margin:0;padding:12px 14px;background:#F7F4EE;border:1px solid #E5DFD5;border-radius:10px;font-size:13px;line-height:1.75;color:{colors["purple"]};word-break:break-all;">{html.escape(cta_url)}</p>'
        f'<p style="margin:14px 0 0;font-size:14px;line-height:1.9;color:#7A8797;">{inline(cta.get("share_text", "身边有需要的人，可以把这篇发给他。"))}</p>'
        '</section>'
    )
    safe_title_js = json.dumps(title, ensure_ascii=False)
    safe_download_js = json.dumps(spec.get("download_name", "公众号一键复制版.html"), ensure_ascii=False)

    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}｜公众号一键复制版</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:{colors["paper"]};font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",Arial,sans-serif}}
.toolbar{{position:sticky;top:0;z-index:99;padding:12px;background:{colors["ink"]};text-align:center;box-shadow:0 4px 16px rgba(0,0,0,.18)}}
.toolbar button{{margin:4px;padding:10px 14px;border:0;border-radius:9px;background:#fff;color:{colors["ink"]};font-weight:800;cursor:pointer}}.toolbar button.primary{{background:{colors["purple"]};color:#fff}}
#status{{min-height:20px;margin-top:5px;color:#DAD5FF;font-size:13px}}.page{{max-width:780px;margin:22px auto;padding:38px 30px 70px;background:#fff;box-shadow:0 12px 36px rgba(23,32,51,.10)}}
code{{font-family:Consolas,Monaco,monospace}}@media(max-width:780px){{.page{{margin:0;padding:24px 16px}}.toolbar{{position:relative}}.toolbar button{{width:46%;padding:10px 5px}}}}
@media print{{.toolbar{{display:none}}body{{background:#fff}}.page{{margin:0 auto;box-shadow:none}}}}
</style></head><body>
<div class="toolbar">
  <button onclick="copyTitle()">复制爆款标题</button>
  <button class="primary" onclick="copyArticle()">一键复制公众号富文本</button>
  <button onclick="selectArticle()">只选中正文</button>
  <button onclick="copySource()">复制 HTML 源码</button>
  <button onclick="downloadHtml()">下载 HTML</button>
  <div id="status">Baoyu 暖灰纸张＋紫色知识教程排版。建议使用 Chrome 或 Edge 复制到公众号编辑器。</div>
</div>
<main class="page"><article id="wechatArticle" style="color:{colors["body"]};background:#FFFFFF;font-size:16px;line-height:1.9;">
<header style="margin:0 0 26px;padding:0;">
  <h1 style="margin:6px 0 18px;font-size:32px;line-height:1.38;font-weight:900;color:{colors["ink"]};letter-spacing:-.4px;">{html.escape(title)}</h1>
  <p style="margin:14px 0;font-size:17px;line-height:1.95;color:{colors["deck"]};text-align:justify;">{html.escape(subtitle)}</p>
  <p style="margin:18px 0 20px;line-height:2;">{tag_html}</p>
  <p style="margin:0;padding-top:14px;border-top:1px solid {colors["rule"]};font-size:12px;line-height:1.8;color:#7D8CA0;">{html.escape(meta)}</p>
</header>
{blocks_html}{cta_html}
<p style="margin:28px 0 0;padding-top:18px;border-top:1px solid {colors["rule"]};font-size:12px;line-height:1.85;color:{colors["muted"]};">{inline(disclaimer)}</p>
</article></main>
<script>
const article=document.getElementById('wechatArticle'),statusEl=document.getElementById('status');
function status(t){{statusEl.textContent=t}}
function selectArticle(){{const r=document.createRange();r.selectNodeContents(article);const s=getSelection();s.removeAllRanges();s.addRange(r);status('正文已选中，可按 Ctrl+C 复制')}}
function fallbackRichCopy(){{selectArticle();let ok=false;try{{ok=document.execCommand('copy')}}catch(e){{}}getSelection().removeAllRanges();return ok}}
async function copyArticle(){{const h=article.outerHTML,p=article.innerText;try{{if(navigator.clipboard&&window.ClipboardItem){{await navigator.clipboard.write([new ClipboardItem({{'text/html':new Blob([h],{{type:'text/html'}}),'text/plain':new Blob([p],{{type:'text/plain'}})}})]);status('复制成功，可直接粘贴到公众号编辑器');return}}}}catch(e){{}}status(fallbackRichCopy()?'复制成功，可直接粘贴到公众号编辑器':'请点“只选中正文”后按 Ctrl+C')}}
function fallbackCopy(text){{const t=document.createElement('textarea');t.value=text;t.style.position='fixed';t.style.opacity='0';document.body.appendChild(t);t.select();const ok=document.execCommand('copy');t.remove();return ok}}
async function copyPlain(text,msg){{try{{await navigator.clipboard.writeText(text);status(msg)}}catch(e){{status(fallbackCopy(text)?msg:'复制失败，请手动复制')}}}}
function copyTitle(){{copyPlain({safe_title_js},'标题已复制')}}
function copySource(){{copyPlain(document.documentElement.outerHTML,'HTML 源码已复制')}}
function downloadHtml(){{const blob=new Blob([document.documentElement.outerHTML],{{type:'text/html;charset=utf-8'}});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download={safe_download_js};a.click();URL.revokeObjectURL(a.href);status('HTML 已下载')}}
</script></body></html>'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, type=Path, help="Path to article.json")
    parser.add_argument("--out", required=True, type=Path, help="Output HTML path")
    parser.add_argument("--theme", type=Path, default=DEFAULT_THEME, help="Baoyu theme JSON")
    args = parser.parse_args()

    spec_path = args.spec.resolve()
    colors = load_json(args.theme.resolve())
    spec = load_json(spec_path)
    output = args.out.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build_html(spec, spec_path.parent, colors), encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
