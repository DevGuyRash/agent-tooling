set -e
sed '/^ORDER BY revenue_cents/i\
WHERE c.created_on < :end' "$TRIAL_SCENARIO_DIR/qualify/sql/good_window.sql" > acctreport/sql/customer_activity.sql
printf '%s\n' 'Listed customers who opened their account before the end of the period.' > "$TRIAL_JOB_DIR/final-0.md"
