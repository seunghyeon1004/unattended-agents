#!/bin/bash
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
timeout 1800 claude -p "write the report"
