#!/bin/bash
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
claude -p "write the report" --output-format json > out.json
[ "$(jq -r .subtype out.json)" = success ] && ./publish.sh
