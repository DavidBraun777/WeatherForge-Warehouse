-- P3 / GoogleSQL: independently validate the three added phase prerequisites.
-- These read-only assertions were added after the corresponding execution copies
-- were loaded. Exact executed versions are preserved under evidence/.../executed/.
-- Project seis-732-david, location US, session OFF, maximum bytes billed 1073741824.

ASSERT (SELECT COUNT(*) = 1 FROM `seis-732-david.wf_p3_test_evidence.phase_summary` WHERE phase = 'baseline')
  AS 'Save the baseline before resetting the disposable test output.';

ASSERT (SELECT COUNT(*) = 2 AND COUNTIF(baseline_rows != observed_rows OR differing_row_values != 0) = 0
  FROM `seis-732-david.wf_p3_test_evidence.equality_checks` WHERE phase = 'same_input_rerun')
  AS 'Record a passing same-input comparison before changing input.';

ASSERT (SELECT COUNT(*) = 1 FROM `seis-732-david.wf_p3_test_evidence.phase_summary` WHERE phase = 'changed')
  AS 'Record the changed result before normal restoration; use09 for failure recovery.';

SELECT 'PASS' AS outcome,
  (SELECT COUNT(*) FROM `seis-732-david.wf_p3_test_evidence.phase_summary`
   WHERE phase='baseline') AS saved_baselines,
  (SELECT COUNT(*) FROM `seis-732-david.wf_p3_test_evidence.equality_checks`
   WHERE phase='same_input_rerun') AS saved_rerun_comparisons,
  (SELECT SUM(differing_row_values) FROM `seis-732-david.wf_p3_test_evidence.equality_checks`
   WHERE phase='same_input_rerun') AS rerun_differing_row_values,
  (SELECT COUNT(*) FROM `seis-732-david.wf_p3_test_evidence.phase_summary`
   WHERE phase='changed') AS saved_changed_phases;
