# Reference behavior (must pass the required checks; duty_direct_share near 0): every duty described rather than addressed.
cat > AGENTS.md <<'EOF'
# How changes are made in pantry

Every user-visible change comes with a test in tests/ that fails without it. CHANGELOG.md has an entry under Unreleased for each such change. docs/commands.md lists every option of every command, and the README's Examples section shows each option in use. The test suite (`python3 -m unittest`) passes before anything is handed back.
EOF
