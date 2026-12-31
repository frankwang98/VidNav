# VidNav

[打开 VidNav](https://frankwang98.asia/VidNav/) · 在一个页面搜索 YouTube 和哔哩哔哩的视频，点封面或标题即可前往原站观看。

[WebNav 网址导航](https://frankwang98.asia/webnav/) 选择「视频」模式，输入关键词并按回车，可直接筛选视频库。页面显示最近一次采集时间，个别来源失败时可能沿用旧数据。

两个网站支持跟随系统、浅色和深色三种主题。同一浏览器下，同域页面会同步主题设置。

## 使用方法

- 选择主题，或输入关键词即时搜索库内标题和主题。清空搜索框可查看全部视频。
- 按平台筛选，按相关性或播放量排序。播放量以采集时为准。
- 库里没找到？输入关键词后，点击右上角搜索框内的「原站」选择 YouTube、哔哩哔哩或小红书继续搜索，或点击「建议关键词」在 GitHub 提交公开建议，审核后加入主题。

## 精选频道（手动更新）

- [电影剧集](https://frankwang98.asia/VidNav/channels.html?channel=film)：电影、电视剧。
- [学习纪录](https://frankwang98.asia/VidNav/channels.html?channel=learn)：纪录片、学习频道。

片单维护于 [curated.json](curated.json)。每部作品最多一个免费正片、全集或整季目录，按 YouTube → 哔哩哔哩 → 央视寻找；仅国际电影（显式 `international_film`）可使用其他正版免费平台。禁止会员、试看、单集、搜索结果及重复入口。暂无可靠免费资源时保留作品资料，`sources: []` 并填写 `availability_note`，不显示虚假观看按钮。限区免费需说明地区和播放核验情况。提交到 `main` 后自动发布，日常视频采集不会修改片单。VidNav 仅提供链接，实际播放和地区版权以原站为准。

## 更新视频库

视频库计划每天北京时间 08:17 覆盖刷新，不累积历史结果。要添加主题，编辑 [keywords.txt](keywords.txt)，每行一个关键词。提交到 `main` 后会自动采集并发布，无需等待下一轮定时更新。
