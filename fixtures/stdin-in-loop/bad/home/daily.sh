#!/bin/bash
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
while read -r topic; do
  codex exec "write about $topic"
done < topics.txt
