-- P3 / GoogleSQL: export compact observed evidence after the ordered jobs.
-- This query is read-only; raw source extracts are not exported.
-- Project seis-732-david, location US; maximum bytes billed 1073741824.
SELECT TO_JSON_STRING(STRUCT(
  ARRAY(SELECT AS STRUCT snapshot_id, publication_status, raw_row_count, curated_event_count
    FROM `seis-732-david.wf_curated.dim_snapshot`
    WHERE snapshot_id='p2_20261201_01') AS production_capture,
  ARRAY(SELECT AS STRUCT snapshot_id, COUNT(*) AS monthly_rows,
      COUNT(DISTINCT county_fips) AS represented_counties,
      COUNT(DISTINCT hazard) AS hazards, COUNT(DISTINCT month_number) AS months,
      SUM(reported_events) AS reported_events
    FROM `seis-732-david.wf_serving.v_current_county_hazard_month`
    GROUP BY snapshot_id) AS current_report,
  ARRAY(SELECT AS STRUCT * FROM `seis-732-david.wf_serving.v_current_county_hazard_rank`
    WHERE county_rank<=5 ORDER BY hazard,county_rank,county_fips) AS leading_counties,
  ARRAY(SELECT AS STRUCT * FROM `seis-732-david.wf_p3_test_evidence.input_provenance`) AS replay_input,
  ARRAY(SELECT AS STRUCT TO_HEX(SHA256(event_id)) AS selected_event_id_sha256,
      original_state_value,changed_state_value,county_fips,county_name,hazard,
      month_number,original_month_events
    FROM `seis-732-david.wf_p3_test_evidence.change_target`) AS test_target,
  ARRAY(SELECT AS STRUCT * FROM `seis-732-david.wf_p3_test_evidence.change_prediction`) AS prediction,
  ARRAY(SELECT AS STRUCT * FROM `seis-732-david.wf_p3_test_evidence.phase_summary`
    ORDER BY observed_at) AS phases,
  ARRAY(SELECT AS STRUCT * FROM `seis-732-david.wf_p3_test_evidence.equality_checks`
    ORDER BY phase,serving_output) AS full_row_comparisons,
  ARRAY(SELECT AS STRUCT * FROM `seis-732-david.wf_p3_test_evidence.changed_monthly_cells`) AS changed_monthly_cells,
  ARRAY(SELECT AS STRUCT * FROM `seis-732-david.wf_p3_test_evidence.restored_input_check`) AS restored_input
)) AS evidence_json;
