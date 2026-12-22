#!/bin/bash
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
while read -r topic; do
  codex exec "write about $topic" < /dev/null
done < topics.txt
for f in *.md; do claude -p "check $f"; done
cat notes.md | claude -p "summarize"
