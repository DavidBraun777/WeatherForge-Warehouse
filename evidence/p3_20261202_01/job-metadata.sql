-- P3 / GoogleSQL: exact parent-job metadata for the observed run.
-- Read-only; run in project seis-732-david, location US.
SELECT job_id, parent_job_id, creation_time, start_time, end_time, state,
  statement_type, total_bytes_processed, total_bytes_billed, cache_hit,
  error_result.reason AS error_reason, error_result.message AS error_message,
  session_info.session_id AS session_id,
  CHAR_LENGTH(query) AS query_characters,
  TO_HEX(SHA256(TRIM(query))) AS query_sha256
FROM `seis-732-david.region-us.INFORMATION_SCHEMA.JOBS_BY_USER`
WHERE creation_time >= TIMESTAMP('2026-12-02 00:00:00+00')
  AND job_id IN (
    'job_Yr_l81tTPGrHne1-Xh9-4pQQxYJH',
    'job_1MsPnS6vQ-3-A40Fv7h0_XGQNyZu',
    'job_CM3NOCsJaM5X6NZamutPHzMLaBB8',
    'job_3uoZNYUFB8970ytx4yV56iYmmdps',
    'job_lwNiJECNRFYP8NNptOiRLV5HgLbo',
    'job_DpEFQfhiEN8iCXXzaatXCbltGEFy',
    'job_5hNtwckj1GKBMun9-YwfZvCGI_V-',
    'job_a0dw0LfElX7ZI2MXAM0-8HJVLV3e',
    'job_0HcEdH6KgiCJZwgn7AATEMw9F0pq',
    'job_AZBZZwxV0H6IIiu2tmiMUcdABC1x',
    'job_HS1tzHEumF6yNpNmnEKINcQpJceT',
    'job_q-DMD95xYH0R_FFbPfYSFrY16sIE',
    'job_lkHDt5bh5h2_hYN99As4rUEt2VRy',
    'job_y-5Lmy_bZlnMbdYM35WXCl5k7wn3',
    'job_xHVc9BwJufIB5quaWptkIfkmMBYL',
    'job_x35VRO0QuRhfh5Agd_crUeiUWqyc',
    'job_iI7BM07jX2pcItnRN_NzvwB2Xusb',
    'job_WeV-BtSdKnqHMdyzmbqDLIY2kAjM',
    'job_TxkGND6XY-TycLXXYYtS2fFEfRg3'
  )
ORDER BY creation_time;
