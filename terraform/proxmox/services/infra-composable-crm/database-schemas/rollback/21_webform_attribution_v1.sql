-- Isolated exercise or explicitly authorized recovery only.
BEGIN;
DROP TABLE IF EXISTS webform_original_identity;
DROP TABLE IF EXISTS webform_attribution;
DROP TABLE IF EXISTS webform_ads_evidence;
DROP TABLE IF EXISTS webform_attribution_attempts;
DROP TABLE IF EXISTS webform_ads_suppression;
COMMIT;
