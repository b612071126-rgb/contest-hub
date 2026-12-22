# 竞赛网站入口核验记录

核验时间：2026-12-22
核验方式：curl（跟随跳转，浏览器 UA）+ WebFetch 交叉验证。仅做 GET/HEAD 请求，不登录、不提交表单、不写入任何网站。

| 网站 | 官方入口 | 结果 | 说明 |
|---|---|---|---|
| Codeforces | https://codeforces.com/ | 200 | 可访问 |
| AtCoder | https://atcoder.jp/ | 200 | 可访问（首次并行请求超时，串行重试正常） |
| 洛谷 | https://www.luogu.com.cn/ | 200 | 可访问 |
| HackerRank | https://www.hackerrank.com/ | 200 | 可访问 |
| LeetCode | https://leetcode.com/ | 403 → WebFetch 正常 | 脚本请求被拦截，浏览器可正常打开 |
| CodeChef | https://www.codechef.com/ | 200 | 可访问 |
| CSES | https://cses.fi/problemset/ | 200 | 可访问 |
| Project Euler | https://projecteuler.net/ | 403 → WebFetch 正常 | 脚本请求被拦截，浏览器可正常打开 |
| Topcoder | https://www.topcoder.com/ | 200 | 可访问（首次并行超时，串行重试正常） |
| Kaggle | https://www.kaggle.com/competitions | 200 | 可访问（首次并行超时，串行重试正常） |
| 阿里云天池 | https://tianchi.aliyun.com/competition | 200 | 可访问 |
| DrivenData | https://www.drivendata.org/competitions/ | 200 | 可访问 |
| AIcrowd | https://www.aicrowd.com/ | 200 | 可访问 |
| Hugging Face | https://huggingface.co/ | 200 | 可访问（用户清单中注明 huggingface.co 在其网络环境常不可达；本次本机核验正常） |
| Devpost | https://devpost.com/hackathons | 403 → WebFetch 正常 | 脚本请求被拦截，浏览器可正常打开 |
| Major League Hacking | https://mlh.io/ | 302 → https://www.mlh.com/ | 官方跳转，入口有效；保留用户提供的 mlh.io |
| DoraHacks | https://dorahacks.io/ | 200 | 可访问 |
| Unstop | https://unstop.com/ | 200 | 可访问（首次并行超时，串行重试正常） |
| CTFtime | https://ctftime.org/ | 200 | 可访问 |
| picoCTF | https://picoctf.org/ | 000 | 本机 DNS 解析失败（nslookup 超时），WebFetch 也失败。标记「待复核」，未猜测替代链接 |
| CTFlearn | https://ctflearn.com/ | 200 | 可访问（首次并行超时，串行重试正常） |
| 全国3D大赛 | https://3dds.3ddl.net/ | 200 | 可访问 |
| 中国测绘学会 | https://www.csgpc.org/ | 200 | 可访问 |
| 中国建设教育协会 | https://www.cabee.org/ | 200 | 可访问 |
| CLIST | https://clist.by/ | 200 | 可访问 |
| Brabble | https://brabble.ai/ | 200 | 可访问 |

说明：
- 403 表示站点对脚本请求返回禁止，但浏览器 UA 访问正常，属于常见反爬策略，不代表入口失效。
- 000 表示连接未建立。picoCTF 经 DNS 诊断确认本机无法解析，无法判断是否为本机 DNS 问题或站点问题，故如实标记待复核。
- 原始核验输出见 `site_check_results.tsv`（首次并行结果，含因并发导致的超时项），串行重试结果已合并进本表。
