-- 010: Fill only missing legacy decision branches using the staff member's
-- CURRENT assigned branch (not necessarily the branch at the sale date).
-- IMPORTANT: This is an INFERENCE, not a verified historical snapshot.
-- First back up the selected database and pause all Goodwill writers.
-- Run 007 and 009 first. Review the preview rows below.
-- This script is opt-in: change 0 to 1 only AFTER reviewing the preview.

SELECT DATABASE() AS selected_schema;
SELECT COUNT(*) AS missing_branch_decisions
  FROM PRICING_DECISION WHERE Decision_Branch_Id IS NULL;
SELECT COUNT(*) AS candidates_with_current_branch
  FROM PRICING_DECISION d
  JOIN STORE_STAFF ss ON ss.Staff_Id=d.Staff_Id
  JOIN BRANCH b ON b.Branch_Id=ss.Branch_Id
 WHERE d.Decision_Branch_Id IS NULL;
SELECT d.Decision_Id,d.Staff_Id,ss.Branch_Id AS inferred_current_branch_id,
       b.Branch_Name AS inferred_current_branch_name,d.Decision_Datetime
  FROM PRICING_DECISION d
  JOIN STORE_STAFF ss ON ss.Staff_Id=d.Staff_Id
  JOIN BRANCH b ON b.Branch_Id=ss.Branch_Id
 WHERE d.Decision_Branch_Id IS NULL
 ORDER BY d.Decision_Id LIMIT 100;

-- Set to 1 intentionally, after backup and reviewing the affected decisions.
SET @gw_enable_legacy_branch_backfill = 0;

DROP PROCEDURE IF EXISTS gw_backfill_legacy_branch_010;
DELIMITER $$
CREATE PROCEDURE gw_backfill_legacy_branch_010()
BEGIN
  DECLARE v_original_safe_updates INT DEFAULT 1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    SET SESSION SQL_SAFE_UPDATES = v_original_safe_updates;
    RESIGNAL;
  END;
  SET v_original_safe_updates = @@SQL_SAFE_UPDATES;
  IF DATABASE() IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Select the Goodwill schema first';
  END IF;
  IF COALESCE(@gw_enable_legacy_branch_backfill,0) <> 1 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Backfill not enabled: review preview, back up database, set @gw_enable_legacy_branch_backfill=1';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='PRICING_DECISION'
      AND COLUMN_NAME='Decision_Branch_Id'
  ) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Migration 007 is required';
  END IF;

  -- Permanent audit: distinguish inferred branch values from true snapshots.
  -- DDL may commit implicitly; create audit table before starting the transaction.
  CREATE TABLE IF NOT EXISTS GW_LEGACY_BRANCH_BACKFILL_AUDIT (
    Decision_Id BIGINT NOT NULL PRIMARY KEY,
    Staff_Id BIGINT NOT NULL,
    Inferred_Branch_Id BIGINT NOT NULL,
    Inference_Method VARCHAR(64) NOT NULL DEFAULT 'CURRENT_STAFF_ASSIGNMENT',
    Inferred_At TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
  ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

  START TRANSACTION;
  SET SESSION SQL_SAFE_UPDATES = 0;
  INSERT INTO GW_LEGACY_BRANCH_BACKFILL_AUDIT
     (Decision_Id, Staff_Id, Inferred_Branch_Id)
  SELECT d.Decision_Id,d.Staff_Id,ss.Branch_Id
    FROM PRICING_DECISION d
    JOIN STORE_STAFF ss ON ss.Staff_Id=d.Staff_Id
    JOIN BRANCH b ON b.Branch_Id=ss.Branch_Id
   WHERE d.Decision_Branch_Id IS NULL;

  UPDATE PRICING_DECISION d
    JOIN GW_LEGACY_BRANCH_BACKFILL_AUDIT a ON a.Decision_Id=d.Decision_Id
    JOIN BRANCH b ON b.Branch_Id=a.Inferred_Branch_Id
     SET d.Decision_Branch_Id=a.Inferred_Branch_Id
   WHERE d.Decision_Branch_Id IS NULL;
  COMMIT;
  SET SESSION SQL_SAFE_UPDATES = v_original_safe_updates;
END$$
DELIMITER ;

-- The procedure restores SQL_SAFE_UPDATES on success or failure.
CALL gw_backfill_legacy_branch_010();
DROP PROCEDURE gw_backfill_legacy_branch_010;

SELECT COUNT(*) AS remaining_missing_branches
  FROM PRICING_DECISION WHERE Decision_Branch_Id IS NULL;
SELECT COUNT(*) AS total_inferred_branch_snapshots
  FROM GW_LEGACY_BRANCH_BACKFILL_AUDIT;
