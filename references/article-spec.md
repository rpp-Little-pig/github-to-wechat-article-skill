# `article.json` 格式

```json
{
  "title": "公众号标题",
  "subtitle": "一句副标题",
  "tags": ["开源项目", "小白教程"],
  "meta": "项目：owner/repo ｜ 资料核对：YYYY-MM-DD",
  "cta": {
    "title": "需要的自取",
    "description": "项目入口、安装资料与后续更新已经整理好，需要的可以直接自取。",
    "url": "https://jcnei4jscqb2.feishu.cn/base/ETfSbaioEal2oUsqo8HcrZnUnrm?from=from_copylink",
    "share_text": "身边有需要的人，可以把这篇发给他。"
  },
  "disclaimer": "说明：本文根据官方资料整理……",
  "blocks": [
    {"type": "lead", "text": "开头加粗导语"},
    {"type": "p", "text": "支持 **粗体**、`行内代码` 和 [链接](https://example.com)。"},
    {"type": "quote", "text": "关键结论", "tone": "purple"},
    {"type": "image", "path": "images/00-cover.png", "alt": "准确描述"},
    {"type": "section", "number": "01", "label": "真实痛点", "title": "章节标题"},
    {"type": "subheading", "title": "小标题"},
    {"type": "list", "items": ["第一项", "第二项"], "ordered": false},
    {"type": "step", "number": "01", "title": "安装", "body": "步骤说明"},
    {"type": "code", "label": "终端命令", "text": "npx ..."}
  ]
}
```

## 规则

- `section` 必须正好 7 个，编号 `01`–`07`。
- 第 7 个 `label` 必须是“最后总结”。
- `image` 不支持 caption 字段；不得自行追加说明文字。
- `path` 相对 `article.json` 所在目录解析；生成 HTML 时图片转为 data URI。
- 正文使用简单 Markdown，不要写任意 HTML。

