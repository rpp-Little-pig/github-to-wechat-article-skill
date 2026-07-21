#!/usr/bin/env python3
"""Static quality gate for a generated WeChat HTML article."""

from __future__ import annotations

import argparse
import base64
import io
import json
import re
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image


DEFAULT_CTA = "https://jcnei4jscqb2.feishu.cn/base/ETfSbaioEal2oUsqo8HcrZnUnrm?from=from_copylink"
FORBIDDEN_TERMS = ["痛点钩子", "问题拆解", "项目解释", "价值场景", "操作教程", "信任边界", "总结转化"]
AI_MARKERS = [b"trainedalgorithmicmedia", b"openai media services", b"c2pa.actions", b"digitalSourceType"]


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str):
        value = data.strip()
        if value:
            self.parts.append(value)

    def text(self) -> str:
        return "\n".join(self.parts)


def article_fragment(source: str) -> str:
    match = re.search(r'<article\b[^>]*id=["\'](?:wechatArticle|wechat-article)["\'][^>]*>(.*?)</article>', source, re.I | re.S)
    if not match:
        raise ValueError('Missing <article id="wechatArticle"> (legacy "wechat-article" is also accepted)')
    return match.group(1)


def visible_text(fragment: str) -> str:
    parser = TextExtractor()
    parser.feed(fragment)
    return parser.text()


def image_payloads(fragment: str) -> list[tuple[str, bytes]]:
    sources = re.findall(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', fragment, re.I | re.S)
    result = []
    for index, src in enumerate(sources):
        if not src.startswith("data:image/") or ";base64," not in src:
            raise ValueError(f"Image {index + 1} is not embedded as a base64 data URI")
        header, encoded = src.split(",", 1)
        result.append((header, base64.b64decode(encoded)))
    return result


def check(args) -> dict:
    source = args.html.read_text(encoding="utf-8")
    fragment = article_fragment(source)
    text = visible_text(fragment)
    failures: list[str] = []
    details: dict = {}

    details["visible_chars"] = len(text)
    if not args.min_chars <= len(text) <= args.max_chars:
        failures.append(f"Visible text length {len(text)} is outside {args.min_chars}–{args.max_chars}")

    labels = re.findall(r"\b(0[1-7]｜[^\n<]{2,20})", text)
    details["section_labels"] = labels
    if len(labels) != args.expected_sections:
        failures.append(f"Expected {args.expected_sections} numbered sections, found {len(labels)}")
    if "07｜最后总结" not in text:
        failures.append("Missing final reader-facing label: 07｜最后总结")

    leaked = [term for term in FORBIDDEN_TERMS if term in text]
    details["leaked_framework_terms"] = leaked
    if leaked:
        failures.append("Internal framework terms leaked into article: " + ", ".join(leaked))

    if args.cta_url not in text:
        failures.append("CTA does not contain the required Feishu URL")
    details["has_cta"] = args.cta_url in text
    if "官方资料与延伸阅读" in text:
        failures.append("Article ends with a source-list module instead of the CTA ending")
    if text.find("07｜最后总结") > text.find("需要的自取"):
        failures.append("CTA appears before the final summary")

    caption_count = len(re.findall(r'<img\b[^>]*>\s*<(?:span|figcaption)\b', fragment, re.I | re.S))
    details["image_captions"] = caption_count
    if caption_count:
        failures.append(f"Found {caption_count} visible image captions")

    try:
        payloads = image_payloads(fragment)
    except Exception as exc:
        failures.append(str(exc))
        payloads = []
    details["image_count"] = len(payloads)
    if len(payloads) != args.expected_images:
        failures.append(f"Expected {args.expected_images} images, found {len(payloads)}")

    dimensions = []
    for index, (_, payload) in enumerate(payloads):
        try:
            with Image.open(io.BytesIO(payload)) as image:
                dimensions.append(list(image.size))
                minimum = (3600, 1532) if index == 0 else (3840, 2160)
                if image.width < minimum[0] or image.height < minimum[1]:
                    failures.append(f"Image {index + 1} is {image.width}×{image.height}; minimum is {minimum[0]}×{minimum[1]}")
        except Exception as exc:
            failures.append(f"Image {index + 1} cannot be decoded: {exc}")
        lowered = payload.lower()
        markers = [marker.decode("ascii", "ignore") for marker in AI_MARKERS if marker.lower() in lowered]
        if markers:
            failures.append(f"Image {index + 1} contains generative provenance markers: {', '.join(markers)}")
    details["image_dimensions"] = dimensions

    button_labels = ["复制爆款标题", "一键复制公众号富文本", "只选中正文", "复制 HTML 源码", "下载 HTML"]
    missing_buttons = [label for label in button_labels if label not in source]
    details["missing_buttons"] = missing_buttons
    if missing_buttons:
        failures.append("Missing toolbar buttons: " + ", ".join(missing_buttons))
    for function in ["selectArticle", "copyArticle", "copyTitle", "copySource", "downloadHtml"]:
        if f"function {function}" not in source:
            failures.append(f"Missing JavaScript function: {function}")

    details["failures"] = failures
    details["passed"] = not failures
    return details


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", required=True, type=Path)
    parser.add_argument("--cta-url", default=DEFAULT_CTA)
    parser.add_argument("--min-chars", type=int, default=3000)
    parser.add_argument("--max-chars", type=int, default=5000)
    parser.add_argument("--expected-sections", type=int, default=7)
    parser.add_argument("--expected-images", type=int, default=8)
    args = parser.parse_args()
    result = check(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
