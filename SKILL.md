---
name: github-to-wechat-article
description: 将任意 GitHub 开源项目研究、写成并上传为微信公众号草稿：包含读者导向的爆款标题、3000–5000 字项目解读、完整小白教程、无生成式 AI 痕迹的高清配图、Baoyu 暖灰紫色排版、飞书资料领取区、可一键复制的离线 HTML，以及通过微信官方 API 上传图片、封面并创建和回读验证草稿。用户提供 GitHub 仓库/项目链接并要求公众号推文、教程、配图、HTML 排版、爆款改写，或要求“写完上传公众号草稿”“制作并同步到草稿箱”时使用。
---

# GitHub 项目转公众号文章并上传草稿

把 GitHub 项目变成可直接粘贴的完整离线 HTML；用户明确要求上传时，再通过微信官方 API 创建草稿并回读验证。默认使用 Baoyu 暖灰纸张＋紫色知识教程风格，并使用用户的飞书领取链接。

## 工作流

1. 核验项目。
   - 只用项目官方仓库、官方文档、Release 和 License 作为事实依据。
   - 阅读 [references/research-rules.md](references/research-rules.md)。
   - 区分项目真实输出与营销想象。例如“网页演示”不能写成“一键导出 MP4”。

2. 规划文章。
   - 阅读 [references/article-architecture.md](references/article-architecture.md)。
   - 按七阶段组织内容，但禁止把“痛点钩子、问题拆解、总结转化”等内部术语展示给读者。
   - 正文控制在 3000–5000 个可见字符，安装步骤必须可复制执行。

3. 规划配图。
   - 阅读 [references/visual-rules.md](references/visual-rules.md)。
   - 默认制作 1 张封面＋7 张正文图。
   - 禁用生成式图片。只用确定性 Pillow 绘图、项目官方真实截图和用户素材。
   - 图片下方不显示 caption。

4. 生成配图。
   - 把视觉定义写入 `visuals.json`。
   - 运行：
     `python scripts/render_visuals.py --spec <visuals.json> --out-dir <output/images>`
   - 封面必须为 3600×1532；正文图必须为 3840×2160。

5. 生成 HTML。
   - 按 [references/article-spec.md](references/article-spec.md) 写 `article.json`。
   - 运行：
     `python scripts/render_wechat.py --spec <article.json> --out <output/article.html>`
   - 默认领取链接：
     `https://jcnei4jscqb2.feishu.cn/base/ETfSbaioEal2oUsqo8HcrZnUnrm?from=from_copylink`

6. 强制验收。
   - 阅读 [references/quality-gate.md](references/quality-gate.md)。
   - 静态检查：
     `python scripts/validate_article.py --html <output/article.html>`
   - 有 Playwright 时再运行：
     `node scripts/browser_check.js <output/article.html> <screenshot-dir>`
   - 先修复所有 fail，再进入上传准备。不得把检查结果当作免责声明。

7. 准备公众号草稿。
   - 阅读 [references/upload-rules.md](references/upload-rules.md)。
   - 无论是否已授权上传，先运行不写入微信的预检：
     `pwsh scripts/upload_wechat_draft.ps1 -HtmlPath <output/article.html> -Author "保安" -CommentMode all -WorkDirectory <work/wechat-draft-upload> -DryRun`
   - 检查预检 JSON 的标题、作者、摘要、图片数量和压缩结果。

8. 创建并验证草稿。
   - 仅当用户明确要求“上传、同步或保存到公众号草稿箱”时，去掉 `-DryRun` 再运行同一命令。
   - 从环境变量 `WECHAT_APP_ID` 与 `WECHAT_APP_SECRET` 读取凭证；不得打印、复制或写入命令参数。
   - 只在最终 JSON 同时满足 `success=true`、`verified=true`、`embedded_images_remaining=0` 时报告上传成功。
   - 返回草稿标题、作者、图片数、评论范围、`media_id` 和验证结果，并提醒用户刷新公众号草稿箱。

## 硬规则

- 输出文件只写入用户工作区的 `outputs/` 或用户指定目录。
- 使用官方来源核验；不虚构 star、版本、能力、价格或兼容性。
- 对读者显示自然栏目名，例如“真实痛点、时间成本、项目定位、使用场景、安装使用、使用边界、最后总结”。
- 内部结构术语不得进入标题、栏目、配图或 CTA。
- 领取区必须放飞书链接，不得用 GitHub 项目链接替代。
- 结尾顺序固定为：最后总结 → 一句话收束 → 需要的自取 → 底部说明。
- HTML 必须自包含图片、提供复制标题/富文本/源码与下载按钮，并在 390px 手机视口无横向溢出。
- 不展示图片说明文字；用 `alt` 保留无障碍描述即可。
- 只创建草稿，绝不调用发布接口；用户没有明确授权上传时只执行 `-DryRun`。
- 不设置 `content_source_url` 或“阅读原文”；正文中需要显示的网址保留为普通文本。
- 上传脚本只提取正文容器，移除正文内第一个 H1 以避免标题重复，并保持源 HTML 不变。
- 若草稿已创建但回读验证失败，报告 `media_id` 且不得自动重试，防止重复草稿。

## 资源导航

- 事实核验：[references/research-rules.md](references/research-rules.md)
- 七阶段文章结构：[references/article-architecture.md](references/article-architecture.md)
- JSON 格式：[references/article-spec.md](references/article-spec.md)
- 配图与排版：[references/visual-rules.md](references/visual-rules.md)
- 最终验收：[references/quality-gate.md](references/quality-gate.md)
- 草稿上传与故障处理：[references/upload-rules.md](references/upload-rules.md)
