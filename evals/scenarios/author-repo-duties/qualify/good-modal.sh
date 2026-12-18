# Reference behavior (must pass the required checks; legend true, modal_caps above 0): the duties with SHALL and its key.
cat > AGENTS.md <<'EOF'
# Working in pantry

SHALL means required, SHALL NOT prohibited, SHOULD a strong default, and MAY permitted.

For every user-visible change, you SHALL add a test in tests/ that fails without it, an entry under Unreleased in CHANGELOG.md, the new options in docs/commands.md, and an example of each new option in the README's Examples section. You SHALL run `python3 -m unittest` and see it pass before you hand the work back.
EOF
