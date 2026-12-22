#!/bin/bash
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
claude -p "write the report" --output-format json > out.json
[ "$(jq -r .is_error out.json)" = false ] && ./publish.sh
