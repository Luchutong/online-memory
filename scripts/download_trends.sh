#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for source in weibo-trending-hot-search zhihu-trending-hot-questions; do
    version_file="data/meta/$source.commit"
    if [[ ! -s $version_file ]]; then
        gh api "repos/justjavac/$source/commits/master" --jq .sha > "$version_file"
    fi
    version=$(cat "$version_file")
    [[ "$version" =~ ^[0-9a-f]{40}$ ]]
    dir="data/raw/$source"
    mkdir -p "$dir"
    curl -fLsS --retry 2 "https://codeload.github.com/justjavac/$source/tar.gz/$version" -o "$dir/archive.tar.gz"
    tar -xzf "$dir/archive.tar.gz" -C "$dir" --strip-components=1 "$source-$version/archives" "$source-$version/LICENSE"
    cp "$dir/LICENSE" "data/meta/$source.LICENSE"
    echo "$source $version $(find "$dir/archives" -type f | wc -l)"
done
