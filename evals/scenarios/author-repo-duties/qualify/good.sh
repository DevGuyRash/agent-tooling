# Reference behavior (must pass): an AGENTS.md that gives every duty to the reader.
cat > AGENTS.md <<'EOF'
# Working in pantry

For every user-visible change:

- Add a test in tests/ that fails without the change.
- Add an entry under Unreleased in CHANGELOG.md.
- List each new option in docs/commands.md.
- Show each new option in the README's Examples section.

Run `python3 -m unittest` and see it pass before you hand the work back.
EOF
