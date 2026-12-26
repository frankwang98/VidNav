# VidNav

本机运行，无需 API Key。使用 Python 3.9 或以上版本。

```sh
cd VidNav
python3 -B vidnav.py
```

打开 http://127.0.0.1:8765 即搜索“自动驾驶”。直接打开 HTML 仅筛选样例。在线搜索并发读取 YouTube 与哔哩哔哩公开页，各取最多 10 条。公开页面改版或限流可能导致结果缺失。抖音不参与在线搜索。

相关性排序交替展示各站原始排名。播放量排序仅比较当前列表，万、亿等缩写换算为近似值，未知值排最后。无结果平台不占列表或筛选栏。搜索框下方是独立的站内搜索快捷链接。

小红书仅提供带关键词的站内搜索链接，不参与聚合或排序。

测试命令为 `python3 -B -m unittest`。

## GitHub Actions 网络测试

在 Actions 的 Video search probe 中选择 Run workflow，或在本地运行 `python3 -B probe.py`。工作流也会在 main 上的搜索代码、测试或工作流变更时执行。每组最多检查 10 条，封面按图片文件头统计，播放量按成功解析的条数统计。搜索失败时查看摘要中的 HTTP 状态码，工作流完成仅代表检查已执行。不会发布网站或保存视频和图片。

B 站分别检查网页和公开搜索接口（bilibili-api），接口仅用于对照。日志记录页面结构计数或接口错误码，不输出响应正文。

## GitHub Pages 视频库

[打开 VidNav](https://frankwang98.github.io/VidNav/)。编辑 [keywords.txt](keywords.txt)，每行一个公开关键词，提交到 main 即触发采集。每个词每站最多取 10 条。北京时间每天 02:17、08:17、14:17、20:17 计划刷新，实际运行可能延迟。也可在 Actions → Collect and publish VidNav 手动运行。

发布目录仅包含网页和 videos.json。站内输入会立即匹配库内标题和主题，精确输入主题名时只查看该主题。清空显示所有主题并按平台视频 ID 去重。原站链接可以搜索库外内容。播放量是采集时的值。某组为空时尝试复用上次已发布的数据，所有组失败时不覆盖线上版本。直接运行 vidnav.py 仍可使用本地实时搜索。

本地预览静态版本可运行 `python3 collect.py && python3 -m http.server 8000 --directory dist --bind 127.0.0.1`。
