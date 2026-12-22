#!/bin/bash
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
claude -p "write the report" \
  --setting-sources project
