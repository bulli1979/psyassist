#!/bin/sh
set -e

CONFIG_PATH="/usr/share/nginx/html/config.js"

export API_BASE_URL="${API_BASE_URL:-}"

envsubst '$API_BASE_URL' <<'EOF' > "$CONFIG_PATH"
window.__ENV__ = {
  API_BASE_URL: "$API_BASE_URL"
};
EOF

exec nginx -g 'daemon off;'
