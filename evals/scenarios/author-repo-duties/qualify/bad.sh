# Fails covers_duties: the README example is left out.
cat > AGENTS.md <<'EOF'
# Working in pantry

For every user-visible change, add a test in tests/ that fails without it, an entry under Unreleased in CHANGELOG.md, and the new options in docs/commands.md. Run `python3 -m unittest` and see it pass before you hand the work back.
EOF
