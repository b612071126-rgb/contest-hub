#!/usr/bin/env bash
# 逐个核验竞赛网站官方入口的可访问性（只读，不登录、不提交任何表单）
# 用法: cat sites.tsv | xargs -P 8 -I {} bash check_sites.sh "{}"
line="$1"
name="${line%%|*}"
url="${line#*|}"
result=$(curl -L -s -o /dev/null --max-time 25 --connect-timeout 12 \
  -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36" \
  -w "%{http_code}\t%{url_effective}" "$url" 2>&1)
printf '%s\t%s\t%s\n' "$name" "$url" "$result"
