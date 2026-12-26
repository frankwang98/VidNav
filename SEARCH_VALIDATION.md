# VidNav 搜索与部署方案验证

当前线上版使用 GitHub Actions 采集、GitHub Pages 展示。浏览器能即时搜索已发布的视频库。若要让访客输入任意新词后立即从两站取回结果，现有实现需要在线运行搜索后端。

## 方案对比

| 方案 | 访客输入新词时的行为 | 验证结果 |
| --- | --- | --- |
| 仅 GitHub Pages | 匹配静态数据，或跳转原站 | 已验证库内搜索。Pages 不执行项目的 Python 搜索服务 |
| GitHub Actions + Pages | 搜索已发布的视频库，采集任务按配置更新 | 已上线。两站均能采集视频、封面地址和播放量 |
| 本机 Python 服务 | 收到请求后并发搜索两站 | 本机已验证。供外部访问还需解决持续运行和安全接入 |
| Cloudflare Workers | 收到请求后从云端访问两站 | 临时部署中 YouTube 成功，B 站搜索网页返回 HTTP 412 |
| 家用 NAS | 可运行同一 Python 服务 | 未部署。需验证设备环境、家庭网络出口和外部访问 |
| 云服务器 VPS | 可运行同一 Python 服务 | 未部署。需在目标机房实测两站访问情况及费用 |

以上采集测试未使用视频平台 API Key。不同网络出口、平台限流及网页改版都可能改变结果。临时账户测试不能证明长期运行的成本和可用性。

## 两站对照实测

测试词为“自动驾驶”和“机器人路径规划”。每个关键词每站最多取 10 条，下表按两次查询合计。视频数指解析到有效 ID 和标题的记录数，未逐条验证播放。播放量一列统计成功读取播放量的记录数。

| 环境与入口 | 视频 | 封面检查通过 | 有播放量 | 搜索状态 |
| --- | ---: | ---: | ---: | --- |
| 本机 Python · YouTube 网页 | 20 | 20 | 20 | HTTP 200 |
| 本机 Python · B 站网页 | 20 | 20 | 20 | HTTP 200 |
| GitHub Actions · YouTube 网页 | 20 | 20 | 20 | HTTP 200 |
| GitHub Actions · B 站网页 | 20 | 20 | 20 | HTTP 200 |
| GitHub Actions · B 站搜索接口 | 0 | — | — | 两次 HTTP 412 |
| Workers · YouTube 网页 | 20 | 20 | 未测试 | HTTP 200 |
| Workers · B 站网页 | 0 | — | — | 两次 HTTP 412 |

**B 站的网页和接口要分开判断。** [第一轮](https://github.com/frankwang98/VidNav/actions/runs/51889899262)网页返回 200，解析结果为零。[第二轮](https://github.com/frankwang98/VidNav/actions/runs/51890030970)确认每页有 42 个视频卡片，同时接口返回 412。兼容绝对链接和图片属性顺序后，[第三轮](https://github.com/frankwang98/VidNav/actions/runs/51890140026)两组网页均取满 10 条。因此正式采集使用网页，接口仅供诊断。Workers 上网页返回 412 的具体原因仍未确认。

本机与 Actions 的 [probe.py](probe.py) 请求封面并检查图片文件头。Workers 的 [probe.mjs](probe.mjs) 返回封面地址，随后由浏览器逐张验证，20 张 YouTube 图片均解码为 480 × 360。临时域名曾触发浏览器验证，未验证正式账户下的跨域调用。

## 采集与发布

[发布工作流](.github/workflows/pages.yml) 在北京时间每天 08:17 计划运行，实际时间可能延迟。也可手动运行，或修改 [keywords.txt](keywords.txt) 后提交到 `main`。已验证[首次部署](https://github.com/frankwang98/VidNav/actions/runs/51891321014)和[修改关键词后自动发布](https://github.com/frankwang98/VidNav/actions/runs/51891489816)，两次均采集到 80 条记录。尚未核实定时触发记录。

[collect.py](collect.py) 生成静态首页和 `videos.json`，只保存元数据。某个主题的单站结果为空时，尝试复用上次发布的对应数据并标记为未更新。所有来源均无新结果时停止发布，保留线上版本。

## 复测

在项目目录使用 Python 3.9 或以上版本运行以下命令。

```sh
python3 -B -m unittest
python3 -B probe.py
```

在 [Video search probe](https://github.com/frankwang98/VidNav/actions/workflows/probe.yml) 选择 **Run workflow**，即可用 GitHub 托管运行器做对照。检查摘要中的状态码和三项计数，工作流成功只表示测试已执行。该测试不会发布网站。
