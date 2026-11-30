-- Goodwill Pricing: scope Brand Tiers to Item Type (009).
-- Run ONCE after migrations 001-008; safe to rerun after successful completion.
-- STOP app writes and BACK UP the selected MySQL schema first.
-- The original Brand Tiers belong to Clothing. Historical uses from any other
-- type are remapped to corresponding new Brand IDs with identical name/description
-- and active flag, preserving prices, guideline IDs, ITEM IDs and decision IDs.
-- Do not run simultaneously with the Goodwill app or another migration.
-- IMPORTANT: DDL commits implicitly; run against a backed-up database.
SELECT DATABASE() AS Selected_Database;

DROP PROCEDURE IF EXISTS gw_prepare_brand_type_009;
DELIMITER $$
CREATE PROCEDURE gw_prepare_brand_type_009()
BEGIN
  DECLARE v_idx VARCHAR(64);
  IF DATABASE() IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Choose the intended Goodwill schema first';
  END IF;
  IF (SELECT COUNT(*) FROM ITEM_TYPE WHERE Item_Type_Name='Clothing') = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Missing Clothing Item Type; cannot assign the existing four Brand Tiers';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='BRAND' AND COLUMN_NAME='Item_Type_Id'
  ) THEN
    ALTER TABLE BRAND ADD COLUMN Item_Type_Id INT NULL;
  END IF;
  -- Old global Brand_Name UNIQUE must not prevent distinct per-type tiers.
  drop_old_unique: LOOP
    SELECT MIN(name) INTO v_idx FROM (
      SELECT INDEX_NAME AS name FROM information_schema.STATISTICS
       WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='BRAND'
         AND INDEX_NAME<>'PRIMARY' AND NON_UNIQUE=0
       GROUP BY INDEX_NAME
      HAVING SUM(CASE WHEN COLUMN_NAME='Brand_Name' THEN 1 ELSE 0 END)>0
         AND SUM(CASE WHEN COLUMN_NAME='Item_Type_Id' THEN 1 ELSE 0 END)=0
    ) x;
    IF v_idx IS NULL THEN LEAVE drop_old_unique; END IF;
    SET @gw_brand_sql=CONCAT('ALTER TABLE BRAND DROP INDEX `',
                            REPLACE(v_idx,'`','``'),'`');
    PREPARE gw_stmt FROM @gw_brand_sql;
    EXECUTE gw_stmt;
    DEALLOCATE PREPARE gw_stmt;
  END LOOP;
END$$
DELIMITER ;
CALL gw_prepare_brand_type_009();
DROP PROCEDURE gw_prepare_brand_type_009;

DROP PROCEDURE IF EXISTS gw_migrate_brand_type_009;
DELIMITER $$
CREATE PROCEDURE gw_migrate_brand_type_009()
BEGIN
  DECLARE v_clothing INT;
  DECLARE v_old INT;
  DECLARE v_type INT;
  DECLARE v_new INT;
  DECLARE v_next INT;
  DECLARE v_name VARCHAR(50);
  DECLARE v_description VARCHAR(255);
  DECLARE v_active TINYINT;
  DECLARE finished INT DEFAULT 0;
  DECLARE c CURSOR FOR
    SELECT old_brand_id, target_type_id FROM gw_brand_009_mismatch
    ORDER BY target_type_id, old_brand_id;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET finished=1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  SELECT MIN(Item_Type_Id) INTO v_clothing
    FROM ITEM_TYPE WHERE Item_Type_Name='Clothing';
  IF v_clothing IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Clothing Item Type missing';
  END IF;
  CREATE TEMPORARY TABLE IF NOT EXISTS gw_brand_009_mismatch (
    old_brand_id INT NOT NULL, target_type_id INT NOT NULL,
    PRIMARY KEY(old_brand_id,target_type_id)
  ) ENGINE=InnoDB;
  TRUNCATE TABLE gw_brand_009_mismatch;
  START TRANSACTION;
  -- Existing (unassigned) Brand Tiers are Clothing tiers, not shared tiers.
  UPDATE BRAND SET Item_Type_Id=v_clothing
    WHERE Brand_Id>0 AND Item_Type_Id IS NULL;
  INSERT IGNORE INTO gw_brand_009_mismatch (old_brand_id,target_type_id)
    SELECT u.Brand_Id, u.Item_Type_Id FROM (
      SELECT Brand_Id,Item_Type_Id FROM PRICING_GUIDELINE
      UNION SELECT Brand_Id,Item_Type_Id FROM ITEM
    ) u JOIN BRAND b ON b.Brand_Id=u.Brand_Id
    WHERE b.Item_Type_Id <> u.Item_Type_Id;

  OPEN c;
  brand_loop: LOOP
    FETCH c INTO v_old,v_type;
    IF finished=1 THEN LEAVE brand_loop; END IF;
    -- Aggregates always return one row; avoid changing cursor NOT FOUND state.
    SELECT MAX(Brand_Name), MAX(Brand_Description),MAX(Brand_Is_Active)
      INTO v_name,v_description,v_active FROM BRAND WHERE Brand_Id=v_old;
    IF v_name IS NULL THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Missing historical Brand Tier';
    END IF;
    SELECT MIN(Brand_Id) INTO v_new FROM BRAND
     WHERE Item_Type_Id=v_type AND Brand_Name=v_name;
    IF v_new IS NULL THEN
      SELECT COALESCE(MAX(Brand_Id),0)+1 INTO v_next FROM BRAND;
      IF v_next>2147483647 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Brand ID integer limit reached';
      END IF;
      INSERT INTO BRAND (Brand_Id,Brand_Name,Brand_Description,
                         Brand_Is_Active,Item_Type_Id)
      VALUES (v_next,v_name,v_description,v_active,v_type);
      SET v_new=v_next;
    END IF;
    UPDATE PRICING_GUIDELINE SET Brand_Id=v_new
      WHERE Brand_Id=v_old AND Item_Type_Id=v_type;
    UPDATE ITEM SET Brand_Id=v_new
      WHERE Brand_Id=v_old AND Item_Type_Id=v_type;
  END LOOP;
  CLOSE c;

  IF EXISTS(SELECT 1 FROM BRAND WHERE Item_Type_Id IS NULL)
    OR EXISTS(SELECT 1 FROM PRICING_GUIDELINE g JOIN BRAND b ON b.Brand_Id=g.Brand_Id
               WHERE g.Item_Type_Id<>b.Item_Type_Id)
    OR EXISTS(SELECT 1 FROM ITEM i JOIN BRAND b ON b.Brand_Id=i.Brand_Id
               WHERE i.Item_Type_Id<>b.Item_Type_Id) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Brand Tier backfill mismatch; changes rolled back';
  END IF;
  COMMIT;
  DROP TEMPORARY TABLE gw_brand_009_mismatch;
END$$
DELIMITER ;
SET @gw_previous_safe_updates=@@SQL_SAFE_UPDATES;
SET SQL_SAFE_UPDATES=0;
CALL gw_migrate_brand_type_009();
SET SQL_SAFE_UPDATES=@gw_previous_safe_updates;
DROP PROCEDURE gw_migrate_brand_type_009;

DROP PROCEDURE IF EXISTS gw_finalize_brand_type_009;
DELIMITER $$
CREATE PROCEDURE gw_finalize_brand_type_009()
BEGIN
  IF (SELECT IS_NULLABLE FROM information_schema.COLUMNS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='BRAND'
        AND COLUMN_NAME='Item_Type_Id')='YES' THEN
    ALTER TABLE BRAND MODIFY COLUMN Item_Type_Id INT NOT NULL;
  END IF;
  IF NOT EXISTS(SELECT 1 FROM information_schema.STATISTICS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='BRAND'
        AND INDEX_NAME='uq_brand_type_name') THEN
    ALTER TABLE BRAND ADD UNIQUE KEY uq_brand_type_name(Item_Type_Id,Brand_Name);
  END IF;
  IF NOT EXISTS(SELECT 1 FROM information_schema.STATISTICS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='BRAND'
        AND INDEX_NAME='uq_brand_type_id') THEN
    ALTER TABLE BRAND ADD UNIQUE KEY uq_brand_type_id(Item_Type_Id,Brand_Id);
  END IF;
  IF NOT EXISTS(SELECT 1 FROM information_schema.KEY_COLUMN_USAGE
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='BRAND'
        AND CONSTRAINT_NAME='fk_brand_item_type') THEN
    ALTER TABLE BRAND ADD CONSTRAINT fk_brand_item_type
      FOREIGN KEY(Item_Type_Id) REFERENCES ITEM_TYPE(Item_Type_Id);
  END IF;
  IF NOT EXISTS(SELECT 1 FROM information_schema.STATISTICS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='ITEM'
        AND INDEX_NAME='ix_item_brand_type') THEN
    ALTER TABLE ITEM ADD INDEX ix_item_brand_type(Item_Type_Id,Brand_Id);
  END IF;
  IF NOT EXISTS(SELECT 1 FROM information_schema.STATISTICS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='PRICING_GUIDELINE'
        AND INDEX_NAME='ix_guideline_brand_type') THEN
    ALTER TABLE PRICING_GUIDELINE ADD INDEX ix_guideline_brand_type(Item_Type_Id,Brand_Id);
  END IF;
  IF NOT EXISTS(SELECT 1 FROM information_schema.KEY_COLUMN_USAGE
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='ITEM'
        AND CONSTRAINT_NAME='fk_item_type_brand_pair') THEN
    ALTER TABLE ITEM ADD CONSTRAINT fk_item_type_brand_pair
      FOREIGN KEY(Item_Type_Id,Brand_Id) REFERENCES BRAND(Item_Type_Id,Brand_Id);
  END IF;
  IF NOT EXISTS(SELECT 1 FROM information_schema.KEY_COLUMN_USAGE
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='PRICING_GUIDELINE'
        AND CONSTRAINT_NAME='fk_guideline_type_brand_pair') THEN
    ALTER TABLE PRICING_GUIDELINE ADD CONSTRAINT fk_guideline_type_brand_pair
      FOREIGN KEY(Item_Type_Id,Brand_Id) REFERENCES BRAND(Item_Type_Id,Brand_Id);
  END IF;
END$$
DELIMITER ;
CALL gw_finalize_brand_type_009();
DROP PROCEDURE gw_finalize_brand_type_009;

-- Verify: all Brand Tiers have a parent, and no historical references mismatch.
SELECT b.Brand_Id,b.Brand_Name,t.Item_Type_Name,b.Brand_Is_Active
  FROM BRAND b JOIN ITEM_TYPE t ON t.Item_Type_Id=b.Item_Type_Id
 ORDER BY t.Item_Type_Name,b.Brand_Name,b.Brand_Id;
SELECT 'Guideline/type mismatches' AS check_name, COUNT(*) AS problems
  FROM PRICING_GUIDELINE g JOIN BRAND b ON b.Brand_Id=g.Brand_Id
 WHERE g.Item_Type_Id<>b.Item_Type_Id
UNION ALL
SELECT 'Item/type mismatches', COUNT(*)
  FROM ITEM i JOIN BRAND b ON b.Brand_Id=i.Brand_Id
 WHERE i.Item_Type_Id<>b.Item_Type_Id;
