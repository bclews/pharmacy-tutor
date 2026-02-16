#!/usr/bin/env bash
# Smoke tests for the flag system (Step 7)
# Requires: running instance (docker compose up) and a valid invite code
# Usage: INVITE_CODE=beta1 bash smoke_flags.sh

BASE="${BASE_URL:-http://localhost:5173}"
CODE="${INVITE_CODE:?Set INVITE_CODE env var}"
PASS=0
FAIL=0

check() {
  local desc="$1" expected="$2" actual="$3"
  if [ "$actual" = "$expected" ]; then
    echo "  PASS: $desc (got $actual)"
    ((PASS++))
  else
    echo "  FAIL: $desc (expected $expected, got $actual)"
    ((FAIL++))
  fi
}

json_field() {
  # Extract a field from a JSON file, returning "" on any error
  python3 -c "
import json, sys
try:
    data = json.load(open('$1'))
    v = data.get('$2', '')
    print('' if v is None else v)
except Exception:
    print('')
" 2>/dev/null
}

# --- Setup: get token and create a session ---
echo "=== Setup ==="
RESP=$(curl -sf "$BASE/api/auth/verify" \
  -H "Content-Type: application/json" \
  -d "{\"invite_code\": \"$CODE\"}")
if [ -z "$RESP" ]; then
  echo "  ERROR: Could not verify invite code. Is the server running?"
  exit 1
fi
TOKEN=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin).get('token',''))")
if [ -z "$TOKEN" ]; then
  echo "  ERROR: No token in response: $RESP"
  exit 1
fi
echo "  Token: ${TOKEN:0:12}..."

AUTH="Authorization: Bearer $TOKEN"

RESP=$(curl -sf "$BASE/api/sessions" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d '{"scenario_id": "PAIN-001-SIMPLE"}')
SESSION_ID=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin).get('session_id',''))")
if [ -z "$SESSION_ID" ]; then
  echo "  ERROR: Could not create session: $RESP"
  exit 1
fi
echo "  Session: $SESSION_ID"

# --- 1. Flag with comment ---
echo ""
echo "=== 1. Flag with comment ==="
HTTP=$(curl -s -o /tmp/smoke_flag1.json -w "%{http_code}" "$BASE/api/sessions/$SESSION_ID/flag" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d '{"message_index": 0, "comment": "Medically inaccurate"}')
check "returns 200" "200" "$HTTP"
COMMENT=$(json_field /tmp/smoke_flag1.json comment)
check "comment stored" "Medically inaccurate" "$COMMENT"

# --- 2. Flag without comment ---
echo ""
echo "=== 2. Flag without comment ==="
HTTP=$(curl -s -o /tmp/smoke_flag2.json -w "%{http_code}" "$BASE/api/sessions/$SESSION_ID/flag" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d '{"message_index": 0}')
check "returns 200" "200" "$HTTP"
COMMENT=$(json_field /tmp/smoke_flag2.json comment)
check "comment is empty/null" "" "$COMMENT"

# --- 3. Invalid message_index ---
echo ""
echo "=== 3. Invalid message_index ==="
HTTP=$(curl -s -o /dev/null -w "%{http_code}" "$BASE/api/sessions/$SESSION_ID/flag" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d '{"message_index": 999}')
check "out-of-bounds returns 400" "400" "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" "$BASE/api/sessions/$SESSION_ID/flag" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d '{"message_index": -1}')
check "negative returns 400" "400" "$HTTP"

# --- 4. Rate limit: 6th flag returns 429 ---
echo ""
echo "=== 4. Flag limit (5 per session) ==="
# Already have 2 flags from tests 1 & 2 — add 3 more to hit the cap
for i in 3 4 5; do
  curl -s -o /dev/null "$BASE/api/sessions/$SESSION_ID/flag" \
    -H "Content-Type: application/json" \
    -H "$AUTH" \
    -d "{\"message_index\": 0, \"comment\": \"Flag $i\"}"
done
HTTP=$(curl -s -o /dev/null -w "%{http_code}" "$BASE/api/sessions/$SESSION_ID/flag" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d '{"message_index": 0, "comment": "One too many"}')
check "6th flag returns 429" "429" "$HTTP"

# --- 5. HTML stripped from comment ---
echo ""
echo "=== 5. HTML stripping ==="
# Fresh session (previous one hit the limit)
RESP=$(curl -sf "$BASE/api/sessions" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d '{"scenario_id": "PAIN-002-WARFARIN"}')
SID2=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin).get('session_id',''))")
if [ -z "$SID2" ]; then
  echo "  SKIP: Could not create second session"
else
  HTTP=$(curl -s -o /tmp/smoke_flag_html.json -w "%{http_code}" "$BASE/api/sessions/$SID2/flag" \
    -H "Content-Type: application/json" \
    -H "$AUTH" \
    -d '{"message_index": 0, "comment": "<script>alert(1)</script>This was <b>wrong</b>"}')
  check "returns 200" "200" "$HTTP"
  COMMENT=$(json_field /tmp/smoke_flag_html.json comment)
  check "HTML stripped" "alert(1)This was wrong" "$COMMENT"
fi

# --- 6. Comment over 500 chars returns 400 ---
echo ""
echo "=== 6. Comment length limit ==="
LONG=$(python3 -c "print('x' * 501)")
HTTP=$(curl -s -o /dev/null -w "%{http_code}" "$BASE/api/sessions/${SID2:-$SESSION_ID}/flag" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d "{\"message_index\": 0, \"comment\": \"$LONG\"}")
check "501 chars rejected" "400" "$HTTP"

# --- Summary ---
echo ""
echo "=== Results: $PASS passed, $FAIL failed ==="
[ "$FAIL" -eq 0 ] && exit 0 || exit 1
