-- ============================================================================
-- GOODWILL PRICING DECISION SUPPORT SYSTEM | GROUP 3
-- Consolidated fresh-install SQL: original G3 script + migrations 001-010
-- Target: MySQL 8.0.16+ (CHECK constraints enforced).
--
-- INSTRUCTIONS:
-- 1. In MySQL Workbench select a NEW, EMPTY schema as the default schema.
--    Example (only if allowed by your server):
--      CREATE DATABASE goodwill_pricing_rebuild DEFAULT CHARACTER SET utf8mb4;
--      USE goodwill_pricing_rebuild;
-- 2. Review the two settings below, then execute this entire file on a dedicated
--    connection with stop-on-error enabled. Requires CREATE TABLE, CREATE ROUTINE,
--    EXECUTE, ALTER ROUTINE (routine cleanup), SELECT, INSERT and UPDATE privileges.
-- 3. Check the final INSTALLATION COMPLETE result and the row counts.
-- 4. Configure the application to use the new schema. Reset passwords for the
--    accounts you intend to use with: python -m scripts.reset_user_password
--    Original sample hashes are preserved and are NOT usable bcrypt passwords.
--
-- This is NOT an upgrade script or a live database backup. It reconstructs the
-- schema described by the supplied files and their original sample records only.
-- No DROP TABLE, TRUNCATE, DELETE, FOREIGN_KEY_CHECKS=0, or hardcoded live schema.
-- A nonempty target is rejected; this installer is deliberately NOT re-runnable
-- over an existing schema. MySQL DDL auto-commits; if interrupted, use a new empty
-- schema after reviewing the error. Do not delete an existing schema to retry.
-- Do not run concurrently with another installer or the application.
-- ============================================================================

-- Optional: grant Users/Configuration access to exactly one trusted active admin.
-- Leave NULL to preserve the original no-management-privilege default.
-- Example: SET @gw_bootstrap_admin_username = 'kwhitfield';
SET @gw_bootstrap_admin_username = NULL;

-- Migration 010 is opt-in. On the supplied sample data only, changing 0 to 1
-- fills 85 missing decision branches from current staff assignments (all branch 1)
-- and records every inference in GW_LEGACY_BRANCH_BACKFILL_AUDIT.
-- This is inferred attribution, NOT evidence of historical pricing-time location.
-- Leave 0 to retain unknown historical branches.
SET @gw_enable_legacy_branch_backfill = 0;

-- Everything that creates tables or writes data is inside the guarded procedure.
-- No pre-existing routine is dropped to make room for the installer.
DELIMITER $$
CREATE PROCEDURE gw_install_consolidated_g3_20261203()
BEGIN
    DECLARE v_safe_updates INT DEFAULT 1;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET SESSION SQL_SAFE_UPDATES = v_safe_updates;
        RESIGNAL;
    END;

    SET v_safe_updates = @@SESSION.SQL_SAFE_UPDATES;
    IF DATABASE() IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Select a new empty schema first';
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Target schema is not empty; installation stopped without altering existing tables';
    END IF;
    IF @@SESSION.foreign_key_checks <> 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Enable FOREIGN_KEY_CHECKS before installation';
    END IF;
    IF COALESCE(@gw_enable_legacy_branch_backfill, -1) NOT IN (0,1) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Backfill option must be 0 or 1';
    END IF;
    -- Validate the optional administrator selection BEFORE creating any tables.
    IF @gw_bootstrap_admin_username IS NOT NULL AND @gw_bootstrap_admin_username NOT IN
       ('kwhitfield','dokafor','mlindqvist','rcastillo','praman') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bootstrap username must be one of the five supplied active sample administrators';
    END IF;

    -- PART 1. Final table definitions in dependency order.
    -- 003/006: status and description columns. 004/009: scoped parent keys.
    -- 007: nullable branch snapshot. 008: Store Staff role already in base G3.
    -- 001/002/003/010: access, password state/tokens, and audit tables.
    CREATE TABLE `USER_ACCOUNT` (
        `User_Id` INT NOT NULL,
        `User_First_Name` VARCHAR(50) NOT NULL,
        `User_Last_Name` VARCHAR(50) NOT NULL,
        `User_Username` VARCHAR(50) NOT NULL,
        `User_Password_Hash` VARCHAR(255) NOT NULL,
        `User_Email` VARCHAR(100) NOT NULL,
        `User_Is_Active` TINYINT(1) NOT NULL DEFAULT 1,
        `User_Type` VARCHAR(20) NOT NULL,

        PRIMARY KEY (`User_Id`),
        UNIQUE KEY `uq_user_username` (`User_Username`),
        UNIQUE KEY `uq_user_email` (`User_Email`),

        CONSTRAINT `chk_user_type`
            CHECK (`User_Type` IN ('Administrator', 'Store Staff'))
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE `BRANCH` (
        `Branch_Id` INT NOT NULL,
        `Branch_Name` VARCHAR(100) NOT NULL,
        `Branch_Street` VARCHAR(100) NOT NULL,
        `Branch_City` VARCHAR(50) NOT NULL,
        `Branch_State` CHAR(2) NOT NULL,
        `Branch_Zip` VARCHAR(10) NOT NULL,

        `Branch_Is_Active` TINYINT(1) NOT NULL DEFAULT 1,
        `Branch_Description` VARCHAR(255) NULL,

        PRIMARY KEY (`Branch_Id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE `ITEM_TYPE` (
        `Item_Type_Id` INT NOT NULL,
        `Item_Type_Name` VARCHAR(50) NOT NULL,

        `Item_Type_Is_Active` TINYINT(1) NOT NULL DEFAULT 1,
        `Item_Type_Description` VARCHAR(255) NULL,

        PRIMARY KEY (`Item_Type_Id`),
        UNIQUE KEY `uq_item_type_name` (`Item_Type_Name`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE `CATEGORY` (
        `Category_Id` INT NOT NULL,
        `Category_Name` VARCHAR(50) NOT NULL,
        `Category_Description` VARCHAR(255),

        `Category_Is_Active` TINYINT(1) NOT NULL DEFAULT 1,
        `Item_Type_Id` INT NOT NULL,

        PRIMARY KEY (`Category_Id`),
        UNIQUE KEY `uq_category_type_name` (`Item_Type_Id`, `Category_Name`),
        UNIQUE KEY `uq_category_type_id` (`Item_Type_Id`, `Category_Id`),
        CONSTRAINT `fk_category_item_type` FOREIGN KEY (`Item_Type_Id`) REFERENCES `ITEM_TYPE` (`Item_Type_Id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE `BRAND` (
        `Brand_Id` INT NOT NULL,
        `Brand_Name` VARCHAR(50) NOT NULL,
        `Brand_Description` VARCHAR(255),

        `Brand_Is_Active` TINYINT(1) NOT NULL DEFAULT 1,
        `Item_Type_Id` INT NOT NULL,

        PRIMARY KEY (`Brand_Id`),
        UNIQUE KEY `uq_brand_type_name` (`Item_Type_Id`, `Brand_Name`),
        UNIQUE KEY `uq_brand_type_id` (`Item_Type_Id`, `Brand_Id`),
        CONSTRAINT `fk_brand_item_type` FOREIGN KEY (`Item_Type_Id`) REFERENCES `ITEM_TYPE` (`Item_Type_Id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE `ITEM_CONDITION` (
        `Condition_Id` INT NOT NULL,
        `Condition_Name` VARCHAR(50) NOT NULL,
        `Condition_Description` VARCHAR(255),

        `Condition_Is_Active` TINYINT(1) NOT NULL DEFAULT 1,

        PRIMARY KEY (`Condition_Id`),
        UNIQUE KEY `uq_condition_name` (`Condition_Name`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE `ADMINISTRATOR` (
        `Admin_Id` INT NOT NULL,

        PRIMARY KEY (`Admin_Id`),

        CONSTRAINT `fk_admin_user`
            FOREIGN KEY (`Admin_Id`)
            REFERENCES `USER_ACCOUNT` (`User_Id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE `STORE_STAFF` (
        `Staff_Id` INT NOT NULL,
        `Branch_Id` INT NOT NULL,

        PRIMARY KEY (`Staff_Id`),

        CONSTRAINT `fk_staff_user`
            FOREIGN KEY (`Staff_Id`)
            REFERENCES `USER_ACCOUNT` (`User_Id`),

        CONSTRAINT `fk_staff_branch`
            FOREIGN KEY (`Branch_Id`)
            REFERENCES `BRANCH` (`Branch_Id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE `ITEM` (
        `Item_Id` INT NOT NULL,
        `Item_Description` VARCHAR(255) NOT NULL,
        `Item_Received_Date` DATE NOT NULL,
        `Category_Id` INT NOT NULL,
        `Brand_Id` INT NOT NULL,
        `Condition_Id` INT NOT NULL,
        `Item_Type_Id` INT NOT NULL,

        PRIMARY KEY (`Item_Id`),

        CONSTRAINT `fk_item_category`
            FOREIGN KEY (`Category_Id`)
            REFERENCES `CATEGORY` (`Category_Id`),

        CONSTRAINT `fk_item_brand`
            FOREIGN KEY (`Brand_Id`)
            REFERENCES `BRAND` (`Brand_Id`),

        CONSTRAINT `fk_item_condition`
            FOREIGN KEY (`Condition_Id`)
            REFERENCES `ITEM_CONDITION` (`Condition_Id`),

        CONSTRAINT `fk_item_type`
            FOREIGN KEY (`Item_Type_Id`)
            REFERENCES `ITEM_TYPE` (`Item_Type_Id`),
        KEY `ix_item_category_type` (`Item_Type_Id`, `Category_Id`),
        KEY `ix_item_brand_type` (`Item_Type_Id`, `Brand_Id`),
        CONSTRAINT `fk_item_type_category_pair` FOREIGN KEY (`Item_Type_Id`, `Category_Id`) REFERENCES `CATEGORY` (`Item_Type_Id`, `Category_Id`),
        CONSTRAINT `fk_item_type_brand_pair` FOREIGN KEY (`Item_Type_Id`, `Brand_Id`) REFERENCES `BRAND` (`Item_Type_Id`, `Brand_Id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE `PRICING_GUIDELINE` (
        `Guideline_Id` INT NOT NULL,
        `Guideline_Suggested_Price` DECIMAL(8,2) NOT NULL,
        `Guideline_Last_Updated` DATETIME NOT NULL,
        `Guideline_Is_Active` TINYINT(1) NOT NULL DEFAULT 1,
        `Category_Id` INT NOT NULL,
        `Brand_Id` INT NOT NULL,
        `Condition_Id` INT NOT NULL,
        `Admin_Id` INT NOT NULL,
        `Item_Type_Id` INT NOT NULL,

        PRIMARY KEY (`Guideline_Id`),

        CONSTRAINT `fk_guideline_category`
            FOREIGN KEY (`Category_Id`)
            REFERENCES `CATEGORY` (`Category_Id`),

        CONSTRAINT `fk_guideline_brand`
            FOREIGN KEY (`Brand_Id`)
            REFERENCES `BRAND` (`Brand_Id`),

        CONSTRAINT `fk_guideline_condition`
            FOREIGN KEY (`Condition_Id`)
            REFERENCES `ITEM_CONDITION` (`Condition_Id`),

        CONSTRAINT `fk_guideline_admin`
            FOREIGN KEY (`Admin_Id`)
            REFERENCES `ADMINISTRATOR` (`Admin_Id`),

        CONSTRAINT `fk_guideline_item_type`
            FOREIGN KEY (`Item_Type_Id`)
            REFERENCES `ITEM_TYPE` (`Item_Type_Id`),

        CONSTRAINT `chk_guideline_price`
            CHECK (`Guideline_Suggested_Price` > 0),
        KEY `ix_guideline_category_type` (`Item_Type_Id`, `Category_Id`),
        KEY `ix_guideline_brand_type` (`Item_Type_Id`, `Brand_Id`),
        CONSTRAINT `fk_guideline_type_category_pair` FOREIGN KEY (`Item_Type_Id`, `Category_Id`) REFERENCES `CATEGORY` (`Item_Type_Id`, `Category_Id`),
        CONSTRAINT `fk_guideline_type_brand_pair` FOREIGN KEY (`Item_Type_Id`, `Brand_Id`) REFERENCES `BRAND` (`Item_Type_Id`, `Brand_Id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE `PRICING_DECISION` (
        `Decision_Id` INT NOT NULL,
        `Decision_Datetime` DATETIME NOT NULL,
        `Decision_Reason` VARCHAR(255),
        `Decision_Final_Price` DECIMAL(8,2) NOT NULL,
        `Decision_Tag_Number` VARCHAR(20) NOT NULL,
        `Guideline_Id` INT NOT NULL,
        `Staff_Id` INT NOT NULL,
        `Item_Id` INT NOT NULL,

        `Decision_Branch_Id` INT NULL DEFAULT NULL,

        PRIMARY KEY (`Decision_Id`),

        UNIQUE KEY `uq_decision_tag`
            (`Decision_Tag_Number`),

        # One pricing decision per item (one-to-one)
        UNIQUE KEY `uq_decision_item`
            (`Item_Id`),

        CONSTRAINT `fk_decision_guideline`
            FOREIGN KEY (`Guideline_Id`)
            REFERENCES `PRICING_GUIDELINE` (`Guideline_Id`),

        CONSTRAINT `fk_decision_staff`
            FOREIGN KEY (`Staff_Id`)
            REFERENCES `STORE_STAFF` (`Staff_Id`),

        CONSTRAINT `fk_decision_item`
            FOREIGN KEY (`Item_Id`)
            REFERENCES `ITEM` (`Item_Id`),

        CONSTRAINT `chk_decision_price`
            CHECK (`Decision_Final_Price` > 0),
        KEY `ix_decision_branch` (`Decision_Branch_Id`),
        CONSTRAINT `fk_decision_branch` FOREIGN KEY (`Decision_Branch_Id`) REFERENCES `BRANCH` (`Branch_Id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE USER_MODULE_ACCESS (
        User_Id INT NOT NULL,
        Can_Manage_Users_Config TINYINT(1) NOT NULL DEFAULT 0,
        Granted_By_User_Id INT NULL,
        Updated_At DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
            ON UPDATE CURRENT_TIMESTAMP,
        PRIMARY KEY (User_Id),
        CONSTRAINT chk_module_access_flag CHECK (Can_Manage_Users_Config IN (0, 1)),
        CONSTRAINT fk_module_access_admin FOREIGN KEY (User_Id)
            REFERENCES ADMINISTRATOR (Admin_Id),
        CONSTRAINT fk_module_access_grantor_admin FOREIGN KEY (Granted_By_User_Id)
            REFERENCES ADMINISTRATOR (Admin_Id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE USER_PASSWORD_STATE (
        User_Id INT NOT NULL,
        Must_Change_Password TINYINT(1) NOT NULL DEFAULT 0,
        Temp_Password_Expires_At DATETIME NULL,
        Session_Version INT UNSIGNED NOT NULL DEFAULT 0,
        Updated_At DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
            ON UPDATE CURRENT_TIMESTAMP,
        PRIMARY KEY (User_Id),
        CONSTRAINT chk_pwstate_change CHECK (Must_Change_Password IN (0, 1)),
        CONSTRAINT fk_pwstate_account FOREIGN KEY (User_Id)
            REFERENCES USER_ACCOUNT (User_Id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE USER_PASSWORD_TOKEN (
        Token_Id BIGINT NOT NULL AUTO_INCREMENT,
        User_Id INT NOT NULL,
        Token_Hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        Purpose ENUM('invite', 'reset') NOT NULL,
        Created_At DATETIME NOT NULL,
        Expires_At DATETIME NOT NULL,
        Sent_At DATETIME NULL,
        Consumed_At DATETIME NULL,
        PRIMARY KEY (Token_Id),
        UNIQUE KEY uq_pwtoken_hash (Token_Hash),
        KEY ix_pwtoken_user_sent (User_Id, Sent_At),
        CONSTRAINT fk_pwtoken_account FOREIGN KEY (User_Id)
            REFERENCES USER_ACCOUNT (User_Id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE MASTER_DATA_AUDIT (
      Audit_Id BIGINT NOT NULL AUTO_INCREMENT,
      Actor_User_Id INT NOT NULL,
      Entity_Type VARCHAR(30) NOT NULL,
      Entity_Id INT NOT NULL,
      Action_Type VARCHAR(20) NOT NULL,
      Before_Json JSON NULL,
      After_Json JSON NULL,
      Changed_At DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
      PRIMARY KEY (Audit_Id),
      INDEX ix_master_audit_entity (Entity_Type, Entity_Id, Audit_Id),
      INDEX ix_master_audit_actor (Actor_User_Id),
      CONSTRAINT fk_master_audit_admin FOREIGN KEY (Actor_User_Id)
        REFERENCES ADMINISTRATOR (Admin_Id),
      CONSTRAINT chk_master_audit_action CHECK (Action_Type IN ('CREATE', 'UPDATE', 'ACTIVATE', 'DEACTIVATE'))
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE GW_LEGACY_BRANCH_BACKFILL_AUDIT (
        Decision_Id BIGINT NOT NULL PRIMARY KEY,
        Staff_Id BIGINT NOT NULL,
        Inferred_Branch_Id BIGINT NOT NULL,
        Inference_Method VARCHAR(64) NOT NULL DEFAULT 'CURRENT_STAFF_ASSIGNMENT',
        Inferred_At TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    -- PART 2. Original G3 sample data and migration 005 starter catalog.
    -- The original row IDs, prices, timestamps, tags, and hashes are retained.
    -- 004/009: original categories and brand tiers belong to Clothing (ID 1).
    START TRANSACTION;

    INSERT INTO BRANCH (Branch_Id, Branch_Name, Branch_Street, Branch_City, Branch_State, Branch_Zip) VALUES
        (1, 'Goodwill Mount Pleasant', '4529 E Blue Grass Rd', 'Mount Pleasant', 'MI', '48858');

    INSERT INTO USER_ACCOUNT (User_Id, User_First_Name, User_Last_Name, User_Username, User_Password_Hash, User_Email, User_Is_Active, User_Type) VALUES
        (1, 'Karen', 'Whitfield', 'kwhitfield', '6fa70da7b20733bc897dc621016f4c6a5e0085f1b9f836f58a0f48c49f7dda7b', 'karen.whitfield@goodwill-mp.org', TRUE, 'Administrator'),
        (2, 'Daniel', 'Okafor', 'dokafor', 'f3e68e8adc556ac68ce5921dc28abbc11409ec64a231497f41237a070989af57', 'daniel.okafor@goodwill-mp.org', TRUE, 'Administrator'),
        (3, 'Megan', 'Lindqvist', 'mlindqvist', '4548c5a8ee6fc0f6c2428cf091e26cec024ad146aad4c3b9eab730ca9e6ae0f6', 'megan.lindqvist@goodwill-mp.org', TRUE, 'Administrator'),
        (4, 'Robert', 'Castillo', 'rcastillo', 'bba870439b9a97b780cb6abcaffc23be918daa6250404d55585bd1745454d395', 'robert.castillo@goodwill-mp.org', TRUE, 'Administrator'),
        (5, 'Priya', 'Raman', 'praman', 'e36494ac041a0e0f0ee498ec6c5f92f5d9f5dcb342ac6367e98974d967254423', 'priya.raman@goodwill-mp.org', TRUE, 'Administrator'),
        (6, 'Ashley', 'Brennan', 'abrennan', '72a35780ef8271717b9ed88b5af148a6a26d6d50a1f0c6a88d26e5eb127272fa', 'ashley.brennan@goodwill-mp.org', TRUE, 'Store Staff'),
        (7, 'Marcus', 'Hill', 'mhill', '46d371f8e99fcac18637e975220236ca1c87400d2f730d78df7aa7acef3150b1', 'marcus.hill@goodwill-mp.org', TRUE, 'Store Staff'),
        (8, 'Jasmine', 'Patel', 'jpatel', '3e9d04039fcce9fc6a1cc6a4a2f4191cf69ac925f5ec604e64bcc1d193eb028f', 'jasmine.patel@goodwill-mp.org', TRUE, 'Store Staff'),
        (9, 'Tyler', 'Novak', 'tnovak', '4bdc2ec01104947a8fd168fe5f912e69fd61f99884e8ddbc1baee27dcf15844b', 'tyler.novak@goodwill-mp.org', TRUE, 'Store Staff'),
        (10, 'Brianna', 'Cole', 'bcole', '02b6051c3dfba8162fda4a6eb6fd688d403ec6e64243847c13df85a5528e07bd', 'brianna.cole@goodwill-mp.org', TRUE, 'Store Staff'),
        (11, 'Kevin', 'Tran', 'ktran', 'd7bf7a0e86603ed2a4879d013b52e471c487e85fef64358dd4c77d45240a04ae', 'kevin.tran@goodwill-mp.org', TRUE, 'Store Staff'),
        (12, 'Hannah', 'Schultz', 'hschultz', '6ec6a43acd99eef9128c8ece5049e2d54ecd081c779e1b5fe60bf5de8eeb2939', 'hannah.schultz@goodwill-mp.org', TRUE, 'Store Staff'),
        (13, 'Jordan', 'Mitchell', 'jmitchell', 'f54648d53f6a41b9600fd590d060cac2abf36a964dc001f9438a90bb20235d2a', 'jordan.mitchell@goodwill-mp.org', TRUE, 'Store Staff'),
        (14, 'Olivia', 'Reyes', 'oreyes', 'c70c7093e95c9413ca2bf97689b66b5c70b59a203460aaa2478b702f59b03f0f', 'olivia.reyes@goodwill-mp.org', TRUE, 'Store Staff'),
        (15, 'Ethan', 'Bauer', 'ebauer', 'b585ad0fdb3c92d83e12e9965e23550fbb1e53eee82ba20ae626e12c67941a57', 'ethan.bauer@goodwill-mp.org', TRUE, 'Store Staff'),
        (16, 'Samantha', 'Greene', 'sgreene', '741f52729e45a6e7a1455e94c16fc11e988a88e1f8e1be18f8845e0fde9a9467', 'samantha.greene@goodwill-mp.org', TRUE, 'Store Staff'),
        (17, 'Luis', 'Ortega', 'lortega', '930e7241611fd451a413c4677933b12df4b403570ea9507048ad0ed682adde79', 'luis.ortega@goodwill-mp.org', TRUE, 'Store Staff'),
        (18, 'Emily', 'Kowalski', 'ekowalski', '634c1822b604ba2398b70a2670925a28716d3ece43ffadd2840c2afbed1c9896', 'emily.kowalski@goodwill-mp.org', TRUE, 'Store Staff'),
        (19, 'Nathan', 'Price', 'nprice', '1a4f2a87253f0a976c1a82d8aaccf1a0549e00e80c6cd921948f481ca96238a9', 'nathan.price@goodwill-mp.org', FALSE, 'Store Staff'),
        (20, 'Grace', 'Kim', 'gkim', 'eaa54acb745e4e48298f2e5a0db94b2d29da4e34afa8c908dbab83b1285b0320', 'grace.kim@goodwill-mp.org', TRUE, 'Store Staff'),
        (21, 'Dylan', 'Foster', 'dfoster', 'c577d0014b4d178fff1de4b5cfdcedb08552a17184b8d37b7e1d9160bf716ec6', 'dylan.foster@goodwill-mp.org', TRUE, 'Store Staff'),
        (22, 'Natalie', 'Brooks', 'nbrooks', '8f9a4fb40803a4fb1227e1240abd28d508a17ea41f0d59d0481e1f36501ed61c', 'natalie.brooks@goodwill-mp.org', TRUE, 'Store Staff'),
        (23, 'Isaiah', 'Graham', 'igraham', 'bd1414e2dfab94b1f4d21a23252ede51d97307b82a3be0dbb91dfdc8eb437e29', 'isaiah.graham@goodwill-mp.org', TRUE, 'Store Staff'),
        (24, 'Chloe', 'Sanders', 'csanders', 'd8e6307bb048dfeedbaef1d0441555b928acd6030410f5daf1434edb0557f1d8', 'chloe.sanders@goodwill-mp.org', TRUE, 'Store Staff'),
        (25, 'Austin', 'Meyer', 'ameyer', 'cd3deb4fd4cd2b17c5ebb10728919a2c3eba45e7ee3017d0809cc715fdcf93b6', 'austin.meyer@goodwill-mp.org', TRUE, 'Store Staff'),
        (26, 'Taylor', 'Jensen', 'tjensen', '8571fc60e3ceb55e7b1539d44dc4efb9ab3108381bd5ea678c88bdc397648041', 'taylor.jensen@goodwill-mp.org', TRUE, 'Store Staff'),
        (27, 'Brandon', 'Ali', 'bali', '6870dbc6b2e162bb09fd31e4d526d34ef8ad7d90f6344919e4cfcb35d2ffc3a7', 'brandon.ali@goodwill-mp.org', TRUE, 'Store Staff'),
        (28, 'Morgan', 'Hughes', 'mhughes', 'c6b54abb28a936205561290fc492e29f4c71da631729ae1d6ac5a74a415588e5', 'morgan.hughes@goodwill-mp.org', TRUE, 'Store Staff'),
        (29, 'Caleb', 'Ward', 'cward', '1d0b18d8042c16aa0382e3c1d61cf10cc852b30ece276dd25cec624537c48a3e', 'caleb.ward@goodwill-mp.org', TRUE, 'Store Staff'),
        (30, 'Sophia', 'Nguyen', 'snguyen', '6c7553cfc5305721e8d112ce55ca0f8184edff6b733d0d6a0f2c3b43c6f1b77b', 'sophia.nguyen@goodwill-mp.org', TRUE, 'Store Staff'),
        (31, 'Logan', 'Peterson', 'lpeterson', '38a7e9b74bc5b5a1c04f2b855cb96b5622f3443e540ca36dea517bce4f8b8d94', 'logan.peterson@goodwill-mp.org', TRUE, 'Store Staff'),
        (32, 'Mia', 'Dawson', 'mdawson', 'a6ecc937f1e8365a3f11213f938057c2d2a9ca63e06c0119763802bd1781df23', 'mia.dawson@goodwill-mp.org', FALSE, 'Store Staff'),
        (33, 'Ryan', 'Fischer', 'rfischer', '75d2b52c1262d5f7598f2bc45ee6a3e16828f0ab9241aecc51f8172a91440b68', 'ryan.fischer@goodwill-mp.org', TRUE, 'Store Staff'),
        (34, 'Abigail', 'Lopez', 'alopez', 'e89691dc9e452b3d21b353b4d59461b24f64e4d7ce6af5ec938b11ec94307a36', 'abigail.lopez@goodwill-mp.org', TRUE, 'Store Staff'),
        (35, 'Connor', 'Harper', 'charper', 'eb12e601d956552f5a0c47001863e42774b9d3668bc57c0df4ad4d1b3473f078', 'connor.harper@goodwill-mp.org', TRUE, 'Store Staff');

    INSERT INTO ITEM_TYPE (Item_Type_Id, Item_Type_Name) VALUES
        (1, 'Clothing');

    INSERT INTO ITEM_TYPE (Item_Type_Id, Item_Type_Name, Item_Type_Is_Active) VALUES
        (2, 'Furniture', 1),
        (3, 'Home & Kitchen', 1),
        (4, 'Electronics', 1),
        (5, 'Books & Media', 1),
        (6, 'Toys & Games', 1),
        (7, 'Sporting Goods', 1),
        (8, 'Jewelry & Accessories', 1);

    INSERT INTO CATEGORY (Category_Id, Category_Name, Category_Description, Item_Type_Id) VALUES
        (1, 'Jackets', 'Light outerwear like denim, rain and fleece jackets', 1),
        (2, 'Coats', 'Heavy outerwear like winter coats and parkas', 1),
        (3, 'Jeans', 'Denim pants', 1),
        (4, 'Pants & Trousers', 'Non-denim pants like khakis, dress pants and joggers', 1),
        (5, 'Shorts', 'Casual, denim and athletic shorts', 1),
        (6, 'Skirts', 'Skirts of all lengths', 1),
        (7, 'Dresses', 'Casual, work and formal dresses', 1),
        (8, 'T-Shirts & Tops', 'T-shirts, tank tops and casual tops', 1),
        (9, 'Shirts & Blouses', 'Button-up shirts, polos and blouses', 1),
        (10, 'Sweaters', 'Knit pullovers and cardigans', 1),
        (11, 'Sweatshirts', 'Sweatshirts without a hood', 1),
        (12, 'Hoodies', 'Sweatshirts with a hood', 1),
        (13, 'Suits & Blazers', 'Suit jackets, blazers and suit sets', 1),
        (14, 'Sneakers', 'Casual and athletic sneakers', 1),
        (15, 'Boots', 'All boots, including work, rain and winter boots', 1),
        (16, 'Flats', 'Flat casual shoes like ballet flats and loafers', 1),
        (17, 'Dress Shoes', 'Formal shoes like heels and oxfords', 1),
        (18, 'Sandals & Slippers', 'Sandals, flip flops and house slippers', 1),
        (19, 'Handbags', 'Purses, totes and crossbody bags', 1),
        (20, 'Sunglasses', 'All sunglasses', 1),
        (21, 'Accessories', 'Belts, scarves, hats and wallets', 1);

    INSERT INTO CATEGORY (Category_Id, Category_Name, Category_Description, Category_Is_Active, Item_Type_Id) VALUES
        (22, 'Sofas & Couches', NULL, 1, 2),
        (23, 'Chairs', NULL, 1, 2),
        (24, 'Dining Tables', NULL, 1, 2),
        (25, 'Coffee & Side Tables', NULL, 1, 2),
        (26, 'Dressers', NULL, 1, 2),
        (27, 'Bookshelves', NULL, 1, 2),
        (28, 'Desks', NULL, 1, 2),
        (29, 'Bed Frames', NULL, 1, 2),
        (30, 'Cookware', NULL, 1, 3),
        (31, 'Dinnerware', NULL, 1, 3),
        (32, 'Small Appliances', NULL, 1, 3),
        (33, 'Home Decor', NULL, 1, 3),
        (34, 'Bedding', NULL, 1, 3),
        (35, 'Lighting', NULL, 1, 3),
        (36, 'Storage & Organization', NULL, 1, 3),
        (37, 'TVs & Monitors', NULL, 1, 4),
        (38, 'Computers & Tablets', NULL, 1, 4),
        (39, 'Audio Equipment', NULL, 1, 4),
        (40, 'Gaming Consoles', NULL, 1, 4),
        (41, 'Cameras', NULL, 1, 4),
        (42, 'Chargers & Cables', NULL, 1, 4),
        (43, 'Home Electronics', NULL, 1, 4),
        (44, 'Books', NULL, 1, 5),
        (45, 'DVDs & Blu-rays', NULL, 1, 5),
        (46, 'Vinyl Records', NULL, 1, 5),
        (47, 'Music CDs', NULL, 1, 5),
        (48, 'Video Games', NULL, 1, 5),
        (49, 'Board Games', NULL, 1, 5),
        (50, 'Dolls & Action Figures', NULL, 1, 6),
        (51, 'Educational Toys', NULL, 1, 6),
        (52, 'Puzzles', NULL, 1, 6),
        (53, 'Outdoor Toys', NULL, 1, 6),
        (54, 'Plush Toys', NULL, 1, 6),
        (55, 'Building Sets', NULL, 1, 6),
        (56, 'Exercise Equipment', NULL, 1, 7),
        (57, 'Bicycles', NULL, 1, 7),
        (58, 'Outdoor Gear', NULL, 1, 7),
        (59, 'Sports Equipment', NULL, 1, 7),
        (60, 'Camping Gear', NULL, 1, 7),
        (61, 'Necklaces', NULL, 1, 8),
        (62, 'Bracelets', NULL, 1, 8),
        (63, 'Earrings', NULL, 1, 8),
        (64, 'Watches', NULL, 1, 8),
        (65, 'Handbags', NULL, 1, 8),
        (66, 'Belts', NULL, 1, 8),
        (67, 'Scarves', NULL, 1, 8);

    INSERT INTO BRAND (Brand_Id, Brand_Name, Brand_Description, Item_Type_Id) VALUES
        (1, 'No-label', 'Brand tag removed, faded or never present', 1),
        (2, 'Generic', 'Basic mass-market brands such as store brands and fast fashion', 1),
        (3, 'Name brand', 'Widely recognized brands such as Nike, Levi''s, Gap and American Eagle', 1),
        (4, 'Designer', 'Premium labels such as Coach, Michael Kors and Tory Burch', 1);

    INSERT INTO ITEM_CONDITION (Condition_Id, Condition_Name, Condition_Description) VALUES
        (1, 'New with tags', 'Unworn, original retail tags still attached'),
        (2, 'Like new', 'Worn once or twice, no visible wear'),
        (3, 'Good', 'Light wear such as minor fading or pilling, no damage'),
        (4, 'Fair', 'Noticeable wear or a small flaw, still sellable');

    INSERT INTO ADMINISTRATOR (Admin_Id) VALUES
        (1),
        (2),
        (3),
        (4),
        (5);

    INSERT INTO STORE_STAFF (Staff_Id, Branch_Id) VALUES
        (6, 1),
        (7, 1),
        (8, 1),
        (9, 1),
        (10, 1),
        (11, 1),
        (12, 1),
        (13, 1),
        (14, 1),
        (15, 1),
        (16, 1),
        (17, 1),
        (18, 1),
        (19, 1),
        (20, 1),
        (21, 1),
        (22, 1),
        (23, 1),
        (24, 1),
        (25, 1),
        (26, 1),
        (27, 1),
        (28, 1),
        (29, 1),
        (30, 1),
        (31, 1),
        (32, 1),
        (33, 1),
        (34, 1),
        (35, 1);

    INSERT INTO PRICING_GUIDELINE (Guideline_Id, Guideline_Suggested_Price, Guideline_Last_Updated, Guideline_Is_Active, Category_Id, Brand_Id, Condition_Id, Admin_Id, Item_Type_Id) VALUES
        (1, 9.99, '2026-09-04 09:07:00', TRUE, 1, 1, 1, 2, 1),
        (2, 6.99, '2026-09-07 09:14:00', TRUE, 1, 1, 2, 3, 1),
        (3, 5.99, '2026-09-10 09:21:00', TRUE, 1, 1, 3, 4, 1),
        (4, 3.99, '2026-09-13 09:28:00', TRUE, 1, 1, 4, 5, 1),
        (5, 11.99, '2026-09-16 09:35:00', TRUE, 1, 2, 1, 1, 1),
        (6, 8.99, '2026-09-19 09:42:00', TRUE, 1, 2, 2, 2, 1),
        (7, 6.99, '2026-09-22 09:49:00', TRUE, 1, 2, 3, 3, 1),
        (8, 5.99, '2026-09-25 09:56:00', TRUE, 1, 2, 4, 4, 1),
        (9, 18.99, '2026-09-28 10:03:00', TRUE, 1, 3, 1, 5, 1),
        (10, 12.99, '2026-09-03 10:10:00', TRUE, 1, 3, 2, 1, 1),
        (11, 10.99, '2026-09-06 10:17:00', TRUE, 1, 3, 3, 2, 1),
        (12, 7.99, '2026-09-09 10:24:00', TRUE, 1, 3, 4, 3, 1),
        (13, 45.99, '2026-09-12 10:31:00', TRUE, 1, 4, 1, 4, 1),
        (14, 32.99, '2026-09-15 10:38:00', TRUE, 1, 4, 2, 5, 1),
        (15, 25.99, '2026-09-18 10:45:00', TRUE, 1, 4, 3, 1, 1),
        (16, 19.99, '2026-09-21 10:52:00', TRUE, 1, 4, 4, 2, 1),
        (17, 13.99, '2026-09-24 10:59:00', TRUE, 2, 1, 1, 3, 1),
        (18, 9.99, '2026-09-27 11:06:00', TRUE, 2, 1, 2, 4, 1),
        (19, 7.99, '2026-09-02 11:13:00', TRUE, 2, 1, 3, 5, 1),
        (20, 5.99, '2026-09-05 11:20:00', TRUE, 2, 1, 4, 1, 1),
        (21, 18.99, '2026-09-08 11:27:00', TRUE, 2, 2, 1, 2, 1),
        (22, 12.99, '2026-09-11 11:34:00', TRUE, 2, 2, 2, 3, 1),
        (23, 10.99, '2026-09-14 11:41:00', TRUE, 2, 2, 3, 4, 1),
        (24, 7.99, '2026-09-17 11:48:00', TRUE, 2, 2, 4, 5, 1),
        (25, 27.99, '2026-09-20 11:55:00', TRUE, 2, 3, 1, 1, 1),
        (26, 19.99, '2026-09-23 12:02:00', TRUE, 2, 3, 2, 2, 1),
        (27, 15.99, '2026-09-26 12:09:00', TRUE, 2, 3, 3, 3, 1),
        (28, 11.99, '2026-09-01 12:16:00', TRUE, 2, 3, 4, 4, 1),
        (29, 69.99, '2026-09-04 12:23:00', TRUE, 2, 4, 1, 5, 1),
        (30, 49.99, '2026-09-07 12:30:00', TRUE, 2, 4, 2, 1, 1),
        (31, 39.99, '2026-09-10 12:37:00', TRUE, 2, 4, 3, 2, 1),
        (32, 29.99, '2026-09-13 12:44:00', TRUE, 2, 4, 4, 3, 1),
        (33, 6.99, '2026-09-16 12:51:00', TRUE, 3, 1, 1, 4, 1),
        (34, 4.99, '2026-09-19 12:58:00', TRUE, 3, 1, 2, 5, 1),
        (35, 3.99, '2026-09-22 09:05:00', TRUE, 3, 1, 3, 1, 1),
        (36, 2.99, '2026-09-25 09:12:00', TRUE, 3, 1, 4, 2, 1),
        (37, 9.99, '2026-09-28 09:19:00', TRUE, 3, 2, 1, 3, 1),
        (38, 6.99, '2026-09-03 09:26:00', TRUE, 3, 2, 2, 4, 1),
        (39, 5.99, '2026-09-06 09:33:00', TRUE, 3, 2, 3, 5, 1),
        (40, 3.99, '2026-09-09 09:40:00', TRUE, 3, 2, 4, 1, 1),
        (41, 13.99, '2026-09-12 09:47:00', TRUE, 3, 3, 1, 2, 1),
        (42, 9.99, '2026-10-24 10:00:00', FALSE, 3, 3, 2, 3, 1),
        (43, 7.99, '2026-09-18 10:01:00', TRUE, 3, 3, 3, 4, 1),
        (44, 5.99, '2026-09-21 10:08:00', TRUE, 3, 3, 4, 5, 1),
        (45, 34.99, '2026-09-24 10:15:00', TRUE, 3, 4, 1, 1, 1),
        (46, 24.99, '2026-09-27 10:22:00', TRUE, 3, 4, 2, 2, 1),
        (47, 19.99, '2026-09-02 10:29:00', TRUE, 3, 4, 3, 3, 1),
        (48, 14.99, '2026-09-05 10:36:00', TRUE, 3, 4, 4, 4, 1),
        (49, 5.99, '2026-09-08 10:43:00', TRUE, 4, 1, 1, 5, 1),
        (50, 3.99, '2026-09-11 10:50:00', TRUE, 4, 1, 2, 1, 1),
        (51, 3.99, '2026-09-14 10:57:00', TRUE, 4, 1, 3, 2, 1),
        (52, 2.99, '2026-09-17 11:04:00', TRUE, 4, 1, 4, 3, 1),
        (53, 7.99, '2026-09-20 11:11:00', TRUE, 4, 2, 1, 4, 1),
        (54, 5.99, '2026-09-23 11:18:00', TRUE, 4, 2, 2, 5, 1),
        (55, 4.99, '2026-09-26 11:25:00', TRUE, 4, 2, 3, 1, 1),
        (56, 3.99, '2026-09-01 11:32:00', TRUE, 4, 2, 4, 2, 1),
        (57, 11.99, '2026-09-04 11:39:00', TRUE, 4, 3, 1, 3, 1),
        (58, 7.99, '2026-09-07 11:46:00', TRUE, 4, 3, 2, 4, 1),
        (59, 6.99, '2026-09-10 11:53:00', TRUE, 4, 3, 3, 5, 1),
        (60, 4.99, '2026-09-13 12:00:00', TRUE, 4, 3, 4, 1, 1),
        (61, 27.99, '2026-09-16 12:07:00', TRUE, 4, 4, 1, 2, 1),
        (62, 19.99, '2026-09-19 12:14:00', TRUE, 4, 4, 2, 3, 1),
        (63, 15.99, '2026-09-22 12:21:00', TRUE, 4, 4, 3, 4, 1),
        (64, 11.99, '2026-09-25 12:28:00', TRUE, 4, 4, 4, 5, 1),
        (65, 4.99, '2026-09-28 12:35:00', TRUE, 5, 1, 1, 1, 1),
        (66, 2.99, '2026-09-03 12:42:00', TRUE, 5, 1, 2, 2, 1),
        (67, 2.99, '2026-09-06 12:49:00', TRUE, 5, 1, 3, 3, 1),
        (68, 1.99, '2026-09-09 12:56:00', TRUE, 5, 1, 4, 4, 1),
        (69, 5.99, '2026-09-12 09:03:00', TRUE, 5, 2, 1, 5, 1),
        (70, 3.99, '2026-09-15 09:10:00', TRUE, 5, 2, 2, 1, 1),
        (71, 3.99, '2026-09-18 09:17:00', TRUE, 5, 2, 3, 2, 1),
        (72, 2.99, '2026-09-21 09:24:00', TRUE, 5, 2, 4, 3, 1),
        (73, 8.99, '2026-09-24 09:31:00', TRUE, 5, 3, 1, 4, 1),
        (74, 5.99, '2026-09-27 09:38:00', TRUE, 5, 3, 2, 5, 1),
        (75, 4.99, '2026-09-02 09:45:00', TRUE, 5, 3, 3, 1, 1),
        (76, 3.99, '2026-09-05 09:52:00', TRUE, 5, 3, 4, 2, 1),
        (77, 20.99, '2026-09-08 09:59:00', TRUE, 5, 4, 1, 3, 1),
        (78, 14.99, '2026-09-11 10:06:00', TRUE, 5, 4, 2, 4, 1),
        (79, 11.99, '2026-09-14 10:13:00', TRUE, 5, 4, 3, 5, 1),
        (80, 8.99, '2026-09-17 10:20:00', TRUE, 5, 4, 4, 1, 1),
        (81, 4.99, '2026-09-20 10:27:00', TRUE, 6, 1, 1, 2, 1),
        (82, 3.99, '2026-09-23 10:34:00', TRUE, 6, 1, 2, 3, 1),
        (83, 2.99, '2026-09-26 10:41:00', TRUE, 6, 1, 3, 4, 1),
        (84, 2.99, '2026-09-01 10:48:00', TRUE, 6, 1, 4, 5, 1),
        (85, 6.99, '2026-09-04 10:55:00', TRUE, 6, 2, 1, 1, 1),
        (86, 4.99, '2026-09-07 11:02:00', TRUE, 6, 2, 2, 2, 1),
        (87, 3.99, '2026-09-10 11:09:00', TRUE, 6, 2, 3, 3, 1),
        (88, 2.99, '2026-09-13 11:16:00', TRUE, 6, 2, 4, 4, 1),
        (89, 9.99, '2026-09-16 11:23:00', TRUE, 6, 3, 1, 5, 1),
        (90, 6.99, '2026-09-19 11:30:00', TRUE, 6, 3, 2, 1, 1),
        (91, 5.99, '2026-09-22 11:37:00', TRUE, 6, 3, 3, 2, 1),
        (92, 4.99, '2026-09-25 11:44:00', TRUE, 6, 3, 4, 3, 1),
        (93, 24.99, '2026-09-28 11:51:00', TRUE, 6, 4, 1, 4, 1),
        (94, 17.99, '2026-09-03 11:58:00', TRUE, 6, 4, 2, 5, 1),
        (95, 13.99, '2026-09-06 12:05:00', TRUE, 6, 4, 3, 1, 1),
        (96, 10.99, '2026-09-09 12:12:00', TRUE, 6, 4, 4, 2, 1),
        (97, 6.99, '2026-09-12 12:19:00', TRUE, 7, 1, 1, 3, 1),
        (98, 4.99, '2026-09-15 12:26:00', TRUE, 7, 1, 2, 4, 1),
        (99, 3.99, '2026-09-18 12:33:00', TRUE, 7, 1, 3, 5, 1),
        (100, 2.99, '2026-09-21 12:40:00', TRUE, 7, 1, 4, 1, 1),
        (101, 9.99, '2026-09-24 12:47:00', TRUE, 7, 2, 1, 2, 1),
        (102, 6.99, '2026-09-27 12:54:00', TRUE, 7, 2, 2, 3, 1),
        (103, 5.99, '2026-09-02 09:01:00', TRUE, 7, 2, 3, 4, 1),
        (104, 3.99, '2026-09-05 09:08:00', TRUE, 7, 2, 4, 5, 1),
        (105, 13.99, '2026-09-08 09:15:00', TRUE, 7, 3, 1, 1, 1),
        (106, 9.99, '2026-09-11 09:22:00', TRUE, 7, 3, 2, 2, 1),
        (107, 7.99, '2026-09-14 09:29:00', TRUE, 7, 3, 3, 3, 1),
        (108, 5.99, '2026-09-17 09:36:00', TRUE, 7, 3, 4, 4, 1),
        (109, 34.99, '2026-09-20 09:43:00', TRUE, 7, 4, 1, 5, 1),
        (110, 24.99, '2026-09-23 09:50:00', TRUE, 7, 4, 2, 1, 1),
        (111, 19.99, '2026-09-26 09:57:00', TRUE, 7, 4, 3, 2, 1),
        (112, 14.99, '2026-09-01 10:04:00', TRUE, 7, 4, 4, 3, 1),
        (113, 3.99, '2026-09-04 10:11:00', TRUE, 8, 1, 1, 4, 1),
        (114, 2.99, '2026-09-07 10:18:00', TRUE, 8, 1, 2, 5, 1),
        (115, 1.99, '2026-09-10 10:25:00', TRUE, 8, 1, 3, 1, 1),
        (116, 1.99, '2026-09-13 10:32:00', TRUE, 8, 1, 4, 2, 1),
        (117, 4.99, '2026-09-16 10:39:00', TRUE, 8, 2, 1, 3, 1),
        (118, 3.99, '2026-09-19 10:46:00', TRUE, 8, 2, 2, 4, 1),
        (119, 2.99, '2026-09-22 10:53:00', TRUE, 8, 2, 3, 5, 1),
        (120, 1.99, '2026-09-25 11:00:00', TRUE, 8, 2, 4, 1, 1),
        (121, 6.99, '2026-09-28 11:07:00', TRUE, 8, 3, 1, 2, 1),
        (122, 4.99, '2026-09-03 11:14:00', TRUE, 8, 3, 2, 3, 1),
        (123, 3.99, '2026-09-06 11:21:00', TRUE, 8, 3, 3, 4, 1),
        (124, 2.99, '2026-09-09 11:28:00', TRUE, 8, 3, 4, 5, 1),
        (125, 17.99, '2026-09-12 11:35:00', TRUE, 8, 4, 1, 1, 1),
        (126, 12.99, '2026-09-15 11:42:00', TRUE, 8, 4, 2, 2, 1),
        (127, 9.99, '2026-09-18 11:49:00', TRUE, 8, 4, 3, 3, 1),
        (128, 7.99, '2026-09-21 11:56:00', TRUE, 8, 4, 4, 4, 1),
        (129, 4.99, '2026-09-24 12:03:00', TRUE, 9, 1, 1, 5, 1),
        (130, 3.99, '2026-09-27 12:10:00', TRUE, 9, 1, 2, 1, 1),
        (131, 2.99, '2026-09-02 12:17:00', TRUE, 9, 1, 3, 2, 1),
        (132, 2.99, '2026-09-05 12:24:00', TRUE, 9, 1, 4, 3, 1),
        (133, 6.99, '2026-09-08 12:31:00', TRUE, 9, 2, 1, 4, 1),
        (134, 4.99, '2026-09-11 12:38:00', TRUE, 9, 2, 2, 5, 1),
        (135, 3.99, '2026-09-14 12:45:00', TRUE, 9, 2, 3, 1, 1),
        (136, 2.99, '2026-09-17 12:52:00', TRUE, 9, 2, 4, 2, 1),
        (137, 9.99, '2026-09-20 12:59:00', TRUE, 9, 3, 1, 3, 1),
        (138, 6.99, '2026-09-23 09:06:00', TRUE, 9, 3, 2, 4, 1),
        (139, 5.99, '2026-09-26 09:13:00', TRUE, 9, 3, 3, 5, 1),
        (140, 4.99, '2026-09-01 09:20:00', TRUE, 9, 3, 4, 1, 1),
        (141, 24.99, '2026-09-04 09:27:00', TRUE, 9, 4, 1, 2, 1),
        (142, 17.99, '2026-09-07 09:34:00', TRUE, 9, 4, 2, 3, 1),
        (143, 13.99, '2026-09-10 09:41:00', TRUE, 9, 4, 3, 4, 1),
        (144, 10.99, '2026-09-13 09:48:00', TRUE, 9, 4, 4, 5, 1),
        (145, 5.99, '2026-09-16 09:55:00', TRUE, 10, 1, 1, 1, 1),
        (146, 3.99, '2026-09-19 10:02:00', TRUE, 10, 1, 2, 2, 1),
        (147, 3.99, '2026-09-22 10:09:00', TRUE, 10, 1, 3, 3, 1),
        (148, 2.99, '2026-09-25 10:16:00', TRUE, 10, 1, 4, 4, 1),
        (149, 7.99, '2026-09-28 10:23:00', TRUE, 10, 2, 1, 5, 1),
        (150, 5.99, '2026-09-03 10:30:00', TRUE, 10, 2, 2, 1, 1),
        (151, 4.99, '2026-09-06 10:37:00', TRUE, 10, 2, 3, 2, 1),
        (152, 3.99, '2026-09-09 10:44:00', TRUE, 10, 2, 4, 3, 1),
        (153, 11.99, '2026-09-12 10:51:00', TRUE, 10, 3, 1, 4, 1),
        (154, 7.99, '2026-09-15 10:58:00', TRUE, 10, 3, 2, 5, 1),
        (155, 6.99, '2026-09-18 11:05:00', TRUE, 10, 3, 3, 1, 1),
        (156, 4.99, '2026-09-21 11:12:00', TRUE, 10, 3, 4, 2, 1),
        (157, 27.99, '2026-09-24 11:19:00', TRUE, 10, 4, 1, 3, 1),
        (158, 19.99, '2026-09-27 11:26:00', TRUE, 10, 4, 2, 4, 1),
        (159, 15.99, '2026-09-02 11:33:00', TRUE, 10, 4, 3, 5, 1),
        (160, 11.99, '2026-09-05 11:40:00', TRUE, 10, 4, 4, 1, 1),
        (161, 4.99, '2026-09-08 11:47:00', TRUE, 11, 1, 1, 2, 1),
        (162, 3.99, '2026-09-11 11:54:00', TRUE, 11, 1, 2, 3, 1),
        (163, 2.99, '2026-09-14 12:01:00', TRUE, 11, 1, 3, 4, 1),
        (164, 2.99, '2026-09-17 12:08:00', TRUE, 11, 1, 4, 5, 1),
        (165, 6.99, '2026-09-20 12:15:00', TRUE, 11, 2, 1, 1, 1),
        (166, 4.99, '2026-09-23 12:22:00', TRUE, 11, 2, 2, 2, 1),
        (167, 3.99, '2026-09-26 12:29:00', TRUE, 11, 2, 3, 3, 1),
        (168, 2.99, '2026-09-01 12:36:00', TRUE, 11, 2, 4, 4, 1),
        (169, 9.99, '2026-09-04 12:43:00', TRUE, 11, 3, 1, 5, 1),
        (170, 6.99, '2026-09-07 12:50:00', TRUE, 11, 3, 2, 1, 1),
        (171, 5.99, '2026-09-10 12:57:00', TRUE, 11, 3, 3, 2, 1),
        (172, 4.99, '2026-09-13 09:04:00', TRUE, 11, 3, 4, 3, 1),
        (173, 24.99, '2026-09-16 09:11:00', TRUE, 11, 4, 1, 4, 1),
        (174, 17.99, '2026-09-19 09:18:00', TRUE, 11, 4, 2, 5, 1),
        (175, 13.99, '2026-09-22 09:25:00', TRUE, 11, 4, 3, 1, 1),
        (176, 10.99, '2026-09-25 09:32:00', TRUE, 11, 4, 4, 2, 1),
        (177, 6.99, '2026-09-28 09:39:00', TRUE, 12, 1, 1, 3, 1),
        (178, 4.99, '2026-09-03 09:46:00', TRUE, 12, 1, 2, 4, 1),
        (179, 3.99, '2026-09-06 09:53:00', TRUE, 12, 1, 3, 5, 1),
        (180, 2.99, '2026-09-09 10:00:00', TRUE, 12, 1, 4, 1, 1),
        (181, 8.99, '2026-09-12 10:07:00', TRUE, 12, 2, 1, 2, 1),
        (182, 5.99, '2026-09-15 10:14:00', TRUE, 12, 2, 2, 3, 1),
        (183, 4.99, '2026-09-18 10:21:00', TRUE, 12, 2, 3, 4, 1),
        (184, 3.99, '2026-09-21 10:28:00', TRUE, 12, 2, 4, 5, 1),
        (185, 12.99, '2026-09-24 10:35:00', TRUE, 12, 3, 1, 1, 1),
        (186, 8.99, '2026-09-27 10:42:00', TRUE, 12, 3, 2, 2, 1),
        (187, 7.99, '2026-09-02 10:49:00', TRUE, 12, 3, 3, 3, 1),
        (188, 5.99, '2026-09-05 10:56:00', TRUE, 12, 3, 4, 4, 1),
        (189, 31.99, '2026-09-08 11:03:00', TRUE, 12, 4, 1, 5, 1),
        (190, 22.99, '2026-09-11 11:10:00', TRUE, 12, 4, 2, 1, 1),
        (191, 17.99, '2026-09-14 11:17:00', TRUE, 12, 4, 3, 2, 1),
        (192, 13.99, '2026-09-17 11:24:00', TRUE, 12, 4, 4, 3, 1),
        (193, 10.99, '2026-09-20 11:31:00', TRUE, 13, 1, 1, 4, 1),
        (194, 7.99, '2026-09-23 11:38:00', TRUE, 13, 1, 2, 5, 1),
        (195, 5.99, '2026-09-26 11:45:00', TRUE, 13, 1, 3, 1, 1),
        (196, 4.99, '2026-09-01 11:52:00', TRUE, 13, 1, 4, 2, 1),
        (197, 13.99, '2026-09-04 11:59:00', TRUE, 13, 2, 1, 3, 1),
        (198, 9.99, '2026-09-07 12:06:00', TRUE, 13, 2, 2, 4, 1),
        (199, 7.99, '2026-09-10 12:13:00', TRUE, 13, 2, 3, 5, 1),
        (200, 5.99, '2026-09-13 12:20:00', TRUE, 13, 2, 4, 1, 1),
        (201, 20.99, '2026-09-16 12:27:00', TRUE, 13, 3, 1, 2, 1),
        (202, 14.99, '2026-09-19 12:34:00', TRUE, 13, 3, 2, 3, 1),
        (203, 11.99, '2026-09-22 12:41:00', TRUE, 13, 3, 3, 4, 1),
        (204, 8.99, '2026-09-25 12:48:00', TRUE, 13, 3, 4, 5, 1),
        (205, 52.99, '2026-09-28 12:55:00', TRUE, 13, 4, 1, 1, 1),
        (206, 37.99, '2026-09-03 09:02:00', TRUE, 13, 4, 2, 2, 1),
        (207, 29.99, '2026-09-06 09:09:00', TRUE, 13, 4, 3, 3, 1),
        (208, 22.99, '2026-09-09 09:16:00', TRUE, 13, 4, 4, 4, 1),
        (209, 9.99, '2026-09-12 09:23:00', TRUE, 14, 1, 1, 5, 1),
        (210, 6.99, '2026-09-15 09:30:00', TRUE, 14, 1, 2, 1, 1),
        (211, 5.99, '2026-09-18 09:37:00', TRUE, 14, 1, 3, 2, 1),
        (212, 3.99, '2026-09-21 09:44:00', TRUE, 14, 1, 4, 3, 1),
        (213, 11.99, '2026-09-24 09:51:00', TRUE, 14, 2, 1, 4, 1),
        (214, 8.99, '2026-09-27 09:58:00', TRUE, 14, 2, 2, 5, 1),
        (215, 6.99, '2026-09-02 10:05:00', TRUE, 14, 2, 3, 1, 1),
        (216, 5.99, '2026-09-05 10:12:00', TRUE, 14, 2, 4, 2, 1),
        (217, 18.99, '2026-09-08 10:19:00', TRUE, 14, 3, 1, 3, 1),
        (218, 12.99, '2026-09-11 10:26:00', TRUE, 14, 3, 2, 4, 1),
        (219, 10.99, '2026-09-14 10:33:00', TRUE, 14, 3, 3, 5, 1),
        (220, 7.99, '2026-09-17 10:40:00', TRUE, 14, 3, 4, 1, 1),
        (221, 45.99, '2026-09-20 10:47:00', TRUE, 14, 4, 1, 2, 1),
        (222, 32.99, '2026-09-23 10:54:00', TRUE, 14, 4, 2, 3, 1),
        (223, 25.99, '2026-09-26 11:01:00', TRUE, 14, 4, 3, 4, 1),
        (224, 19.99, '2026-09-01 11:08:00', TRUE, 14, 4, 4, 5, 1),
        (225, 11.99, '2026-09-04 11:15:00', TRUE, 15, 1, 1, 1, 1),
        (226, 8.99, '2026-09-07 11:22:00', TRUE, 15, 1, 2, 2, 1),
        (227, 6.99, '2026-09-10 11:29:00', TRUE, 15, 1, 3, 3, 1),
        (228, 5.99, '2026-09-13 11:36:00', TRUE, 15, 1, 4, 4, 1),
        (229, 15.99, '2026-09-16 11:43:00', TRUE, 15, 2, 1, 5, 1),
        (230, 11.99, '2026-09-19 11:50:00', TRUE, 15, 2, 2, 1, 1),
        (231, 8.99, '2026-09-22 11:57:00', TRUE, 15, 2, 3, 2, 1),
        (232, 6.99, '2026-09-25 12:04:00', TRUE, 15, 2, 4, 3, 1),
        (233, 23.99, '2026-09-28 12:11:00', TRUE, 15, 3, 1, 4, 1),
        (234, 16.99, '2026-09-03 12:18:00', TRUE, 15, 3, 2, 5, 1),
        (235, 13.99, '2026-09-06 12:25:00', TRUE, 15, 3, 3, 1, 1),
        (236, 10.99, '2026-09-09 12:32:00', TRUE, 15, 3, 4, 2, 1),
        (237, 59.99, '2026-09-12 12:39:00', TRUE, 15, 4, 1, 3, 1),
        (238, 42.99, '2026-09-15 12:46:00', TRUE, 15, 4, 2, 4, 1),
        (239, 33.99, '2026-09-18 12:53:00', TRUE, 15, 4, 3, 5, 1),
        (240, 25.99, '2026-09-21 09:00:00', TRUE, 15, 4, 4, 1, 1),
        (241, 6.99, '2026-09-24 09:07:00', TRUE, 16, 1, 1, 2, 1),
        (242, 4.99, '2026-09-27 09:14:00', TRUE, 16, 1, 2, 3, 1),
        (243, 3.99, '2026-09-02 09:21:00', TRUE, 16, 1, 3, 4, 1),
        (244, 2.99, '2026-09-05 09:28:00', TRUE, 16, 1, 4, 5, 1),
        (245, 8.99, '2026-09-08 09:35:00', TRUE, 16, 2, 1, 1, 1),
        (246, 5.99, '2026-09-11 09:42:00', TRUE, 16, 2, 2, 2, 1),
        (247, 4.99, '2026-09-14 09:49:00', TRUE, 16, 2, 3, 3, 1),
        (248, 3.99, '2026-09-17 09:56:00', TRUE, 16, 2, 4, 4, 1),
        (249, 12.99, '2026-09-20 10:03:00', TRUE, 16, 3, 1, 5, 1),
        (250, 8.99, '2026-09-23 10:10:00', TRUE, 16, 3, 2, 1, 1),
        (251, 7.99, '2026-09-26 10:17:00', TRUE, 16, 3, 3, 2, 1),
        (252, 5.99, '2026-09-01 10:24:00', TRUE, 16, 3, 4, 3, 1),
        (253, 31.99, '2026-09-04 10:31:00', TRUE, 16, 4, 1, 4, 1),
        (254, 22.99, '2026-09-07 10:38:00', TRUE, 16, 4, 2, 5, 1),
        (255, 17.99, '2026-09-10 10:45:00', TRUE, 16, 4, 3, 1, 1),
        (256, 13.99, '2026-09-13 10:52:00', TRUE, 16, 4, 4, 2, 1),
        (257, 7.99, '2026-09-16 10:59:00', TRUE, 17, 1, 1, 3, 1),
        (258, 5.99, '2026-09-19 11:06:00', TRUE, 17, 1, 2, 4, 1),
        (259, 4.99, '2026-09-22 11:13:00', TRUE, 17, 1, 3, 5, 1),
        (260, 3.99, '2026-09-25 11:20:00', TRUE, 17, 1, 4, 1, 1),
        (261, 10.99, '2026-09-28 11:27:00', TRUE, 17, 2, 1, 2, 1),
        (262, 7.99, '2026-09-03 11:34:00', TRUE, 17, 2, 2, 3, 1),
        (263, 5.99, '2026-09-06 11:41:00', TRUE, 17, 2, 3, 4, 1),
        (264, 4.99, '2026-09-09 11:48:00', TRUE, 17, 2, 4, 5, 1),
        (265, 15.99, '2026-09-12 11:55:00', TRUE, 17, 3, 1, 1, 1),
        (266, 10.99, '2026-09-15 12:02:00', TRUE, 17, 3, 2, 2, 1),
        (267, 8.99, '2026-09-18 12:09:00', TRUE, 17, 3, 3, 3, 1),
        (268, 6.99, '2026-09-21 12:16:00', TRUE, 17, 3, 4, 4, 1),
        (269, 38.99, '2026-09-24 12:23:00', TRUE, 17, 4, 1, 5, 1),
        (270, 27.99, '2026-09-27 12:30:00', TRUE, 17, 4, 2, 1, 1),
        (271, 21.99, '2026-09-02 12:37:00', TRUE, 17, 4, 3, 2, 1),
        (272, 16.99, '2026-09-05 12:44:00', TRUE, 17, 4, 4, 3, 1),
        (273, 4.99, '2026-09-08 12:51:00', TRUE, 18, 1, 1, 4, 1),
        (274, 2.99, '2026-09-11 12:58:00', TRUE, 18, 1, 2, 5, 1),
        (275, 2.99, '2026-09-14 09:05:00', TRUE, 18, 1, 3, 1, 1),
        (276, 1.99, '2026-09-17 09:12:00', TRUE, 18, 1, 4, 2, 1),
        (277, 5.99, '2026-09-20 09:19:00', TRUE, 18, 2, 1, 3, 1),
        (278, 3.99, '2026-09-23 09:26:00', TRUE, 18, 2, 2, 4, 1),
        (279, 3.99, '2026-09-26 09:33:00', TRUE, 18, 2, 3, 5, 1),
        (280, 2.99, '2026-09-01 09:40:00', TRUE, 18, 2, 4, 1, 1),
        (281, 8.99, '2026-09-04 09:47:00', TRUE, 18, 3, 1, 2, 1),
        (282, 5.99, '2026-09-07 09:54:00', TRUE, 18, 3, 2, 3, 1),
        (283, 4.99, '2026-09-10 10:01:00', TRUE, 18, 3, 3, 4, 1),
        (284, 3.99, '2026-09-13 10:08:00', TRUE, 18, 3, 4, 5, 1),
        (285, 20.99, '2026-09-16 10:15:00', TRUE, 18, 4, 1, 1, 1),
        (286, 14.99, '2026-09-19 10:22:00', TRUE, 18, 4, 2, 2, 1),
        (287, 11.99, '2026-09-22 10:29:00', TRUE, 18, 4, 3, 3, 1),
        (288, 8.99, '2026-09-25 10:36:00', TRUE, 18, 4, 4, 4, 1),
        (289, 8.99, '2026-09-28 10:43:00', TRUE, 19, 1, 1, 5, 1),
        (290, 5.99, '2026-09-03 10:50:00', TRUE, 19, 1, 2, 1, 1),
        (291, 4.99, '2026-09-06 10:57:00', TRUE, 19, 1, 3, 2, 1),
        (292, 3.99, '2026-09-09 11:04:00', TRUE, 19, 1, 4, 3, 1),
        (293, 10.99, '2026-09-12 11:11:00', TRUE, 19, 2, 1, 4, 1),
        (294, 7.99, '2026-09-15 11:18:00', TRUE, 19, 2, 2, 5, 1),
        (295, 6.99, '2026-09-18 11:25:00', TRUE, 19, 2, 3, 1, 1),
        (296, 4.99, '2026-09-21 11:32:00', TRUE, 19, 2, 4, 2, 1),
        (297, 16.99, '2026-09-24 11:39:00', TRUE, 19, 3, 1, 3, 1),
        (298, 11.99, '2026-09-27 11:46:00', TRUE, 19, 3, 2, 4, 1),
        (299, 9.99, '2026-09-02 11:53:00', TRUE, 19, 3, 3, 5, 1),
        (300, 7.99, '2026-09-05 12:00:00', TRUE, 19, 3, 4, 1, 1),
        (301, 41.99, '2026-09-08 12:07:00', TRUE, 19, 4, 1, 2, 1),
        (302, 29.99, '2026-09-11 12:14:00', TRUE, 19, 4, 2, 3, 1),
        (303, 23.99, '2026-09-14 12:21:00', TRUE, 19, 4, 3, 4, 1),
        (304, 17.99, '2026-09-17 12:28:00', TRUE, 19, 4, 4, 5, 1),
        (305, 4.99, '2026-09-20 12:35:00', TRUE, 20, 1, 1, 1, 1),
        (306, 3.99, '2026-09-23 12:42:00', TRUE, 20, 1, 2, 2, 1),
        (307, 2.99, '2026-09-26 12:49:00', TRUE, 20, 1, 3, 3, 1),
        (308, 2.99, '2026-09-01 12:56:00', TRUE, 20, 1, 4, 4, 1),
        (309, 6.99, '2026-09-04 09:03:00', TRUE, 20, 2, 1, 5, 1),
        (310, 4.99, '2026-09-07 09:10:00', TRUE, 20, 2, 2, 1, 1),
        (311, 3.99, '2026-09-10 09:17:00', TRUE, 20, 2, 3, 2, 1),
        (312, 2.99, '2026-09-13 09:24:00', TRUE, 20, 2, 4, 3, 1),
        (313, 9.99, '2026-09-16 09:31:00', TRUE, 20, 3, 1, 4, 1),
        (314, 6.99, '2026-09-19 09:38:00', TRUE, 20, 3, 2, 5, 1),
        (315, 5.99, '2026-09-22 09:45:00', TRUE, 20, 3, 3, 1, 1),
        (316, 4.99, '2026-09-25 09:52:00', TRUE, 20, 3, 4, 2, 1),
        (317, 24.99, '2026-09-28 09:59:00', TRUE, 20, 4, 1, 3, 1),
        (318, 17.99, '2026-09-03 10:06:00', TRUE, 20, 4, 2, 4, 1),
        (319, 13.99, '2026-09-06 10:13:00', TRUE, 20, 4, 3, 5, 1),
        (320, 10.99, '2026-09-09 10:20:00', TRUE, 20, 4, 4, 1, 1),
        (321, 3.99, '2026-09-12 10:27:00', TRUE, 21, 1, 1, 2, 1),
        (322, 2.99, '2026-09-15 10:34:00', TRUE, 21, 1, 2, 3, 1),
        (323, 1.99, '2026-09-18 10:41:00', TRUE, 21, 1, 3, 4, 1),
        (324, 1.99, '2026-09-21 10:48:00', TRUE, 21, 1, 4, 5, 1),
        (325, 4.99, '2026-09-24 10:55:00', TRUE, 21, 2, 1, 1, 1),
        (326, 3.99, '2026-09-27 11:02:00', TRUE, 21, 2, 2, 2, 1),
        (327, 2.99, '2026-09-02 11:09:00', TRUE, 21, 2, 3, 3, 1),
        (328, 1.99, '2026-09-05 11:16:00', TRUE, 21, 2, 4, 4, 1),
        (329, 6.99, '2026-09-08 11:23:00', TRUE, 21, 3, 1, 5, 1),
        (330, 4.99, '2026-09-11 11:30:00', TRUE, 21, 3, 2, 1, 1),
        (331, 3.99, '2026-09-14 11:37:00', TRUE, 21, 3, 3, 2, 1),
        (332, 2.99, '2026-09-17 11:44:00', TRUE, 21, 3, 4, 3, 1),
        (333, 17.99, '2026-09-20 11:51:00', TRUE, 21, 4, 1, 4, 1),
        (334, 12.99, '2026-09-23 11:58:00', TRUE, 21, 4, 2, 5, 1),
        (335, 9.99, '2026-09-26 12:05:00', TRUE, 21, 4, 3, 1, 1),
        (336, 7.99, '2026-09-01 12:12:00', TRUE, 21, 4, 4, 2, 1),
        (337, 11.99, '2026-10-24 10:00:00', TRUE, 3, 3, 2, 2, 1);

    INSERT INTO ITEM (Item_Id, Item_Description, Item_Received_Date, Category_Id, Brand_Id, Condition_Id, Item_Type_Id) VALUES
        (1, 'Columbia men''s fleece jacket, navy, size L', '2026-10-03', 1, 3, 2, 1),
        (2, 'Old Navy women''s rain jacket, olive, size M, tags attached', '2026-10-05', 1, 2, 1, 1),
        (3, 'Men''s quilted puffer jacket, black, no brand tag, size XL', '2026-10-07', 1, 1, 3, 1),
        (4, 'Levi''s men''s denim trucker jacket, medium wash, size L', '2026-10-10', 1, 3, 4, 1),
        (5, 'Ralph Lauren men''s wool peacoat, charcoal, size M', '2026-10-12', 2, 4, 2, 1),
        (6, 'Canada Goose women''s parka, black, size S', '2026-10-14', 2, 4, 3, 1),
        (7, 'The North Face women''s insulated parka, olive, size M', '2026-10-17', 2, 3, 3, 1),
        (8, 'Time and Tru women''s long puffer coat, black, size L', '2026-10-19', 2, 2, 4, 1),
        (9, 'Levi''s 505 men''s regular fit jeans, dark wash, 34x32', '2026-10-21', 3, 3, 2, 1),
        (10, 'Faded Glory men''s straight leg jeans, light wash, 36x30', '2026-10-24', 3, 2, 4, 1),
        (11, 'Wrangler men''s relaxed fit jeans, 32x32, tags attached', '2026-10-26', 3, 3, 1, 1),
        (12, 'American Eagle women''s mom jeans, medium wash, size 10', '2026-10-28', 3, 3, 2, 1),
        (13, 'Madewell women''s high-rise jeans, dark wash, size 27', '2026-10-02', 3, 4, 2, 1),
        (14, 'Dockers men''s khaki pants, 34x30', '2026-10-05', 4, 3, 2, 1),
        (15, 'A New Day women''s dress pants, black, size 8', '2026-10-07', 4, 2, 3, 1),
        (16, 'Lululemon Align women''s leggings, black, size 6, tags attached', '2026-10-09', 4, 4, 1, 1),
        (17, 'Men''s jogger pants, gray, no label, size M', '2026-10-12', 4, 1, 3, 1),
        (18, 'Nike men''s athletic shorts, black, size L', '2026-10-14', 5, 3, 2, 1),
        (19, 'Old Navy women''s denim shorts, light wash, size 6', '2026-10-16', 5, 2, 3, 1),
        (20, 'Men''s cargo shorts, khaki, no label, size 36', '2026-10-19', 5, 1, 4, 1),
        (21, 'Under Armour women''s running shorts, size S, tags attached', '2026-10-21', 5, 3, 1, 1),
        (22, 'H&M women''s pleated midi skirt, navy, size M', '2026-10-23', 6, 2, 2, 1),
        (23, 'Gap women''s denim mini skirt, size 4', '2026-10-26', 6, 3, 3, 1),
        (24, 'Kate Spade women''s A-line skirt, pink, size 6', '2026-10-28', 6, 4, 2, 1),
        (25, 'Women''s floral maxi skirt, no label, size L', '2026-10-02', 6, 1, 3, 1),
        (26, 'Banana Republic women''s wrap dress, floral, size 8', '2026-10-04', 7, 3, 2, 1),
        (27, 'Michael Kors women''s sheath dress, black, size 6, tags attached', '2026-10-07', 7, 4, 1, 1),
        (28, 'Shein women''s maxi dress, sage green, size M', '2026-10-09', 7, 2, 2, 1),
        (29, 'Lulus women''s cocktail dress, emerald, size S, tags attached', '2026-10-11', 7, 3, 1, 1),
        (30, 'Nike men''s Dri-FIT training t-shirt, gray, size M', '2026-10-14', 8, 3, 2, 1),
        (31, 'Hanes men''s crew neck t-shirt, white, size L', '2026-10-16', 8, 2, 3, 1),
        (32, 'Men''s graphic t-shirt, CMU Chippewas print, size L', '2026-10-18', 8, 1, 3, 1),
        (33, 'Under Armour women''s tech tee, pink, size S, tags attached', '2026-10-21', 8, 3, 1, 1),
        (34, 'Tommy Hilfiger men''s polo shirt, navy, size L', '2026-10-23', 9, 4, 2, 1),
        (35, 'Gap women''s denim shirt, medium wash, size S', '2026-10-25', 9, 3, 2, 1),
        (36, 'Shein women''s floral blouse, size L', '2026-10-28', 9, 2, 4, 1),
        (37, 'Women''s linen button-up shirt, white, no label, size M', '2026-10-02', 9, 1, 2, 1),
        (38, 'Gap women''s cable knit sweater, cream, size M', '2026-10-04', 10, 3, 2, 1),
        (39, 'A New Day women''s cardigan, navy, size S, tags attached', '2026-10-06', 10, 2, 1, 1),
        (40, 'J.Crew women''s cashmere crewneck sweater, gray, size M', '2026-10-09', 10, 4, 2, 1),
        (41, 'Women''s chunky knit sweater, mustard, no label, size L', '2026-10-11', 10, 1, 4, 1),
        (42, 'Champion men''s crewneck sweatshirt, gray, size L', '2026-10-13', 11, 3, 3, 1),
        (43, 'Hanes men''s crewneck sweatshirt, navy, size XL', '2026-10-16', 11, 2, 2, 1),
        (44, 'Columbia men''s quarter-zip fleece pullover, black, size M, tags attached', '2026-10-18', 11, 3, 1, 1),
        (45, 'CMU Chippewas crewneck sweatshirt, maroon, no label, size M', '2026-10-20', 11, 1, 3, 1),
        (46, 'Nike women''s Club fleece hoodie, gray, size M', '2026-10-23', 12, 3, 2, 1),
        (47, 'Champion men''s reverse weave hoodie, black, size L', '2026-10-25', 12, 3, 3, 1),
        (48, 'Old Navy men''s zip-up hoodie, red, size L', '2026-10-27', 12, 2, 4, 1),
        (49, 'Ralph Lauren men''s zip hoodie, navy, size M', '2026-10-01', 12, 4, 2, 1),
        (50, 'Calvin Klein men''s suit jacket, charcoal, size 40R', '2026-10-04', 13, 3, 2, 1),
        (51, 'Hugo Boss men''s wool blazer, navy, size 42R', '2026-10-06', 13, 4, 2, 1),
        (52, 'Ann Taylor women''s blazer, black, size 8, tags attached', '2026-10-08', 13, 3, 1, 1),
        (53, 'Men''s two-piece suit, gray, no label, size 38R', '2026-10-11', 13, 1, 3, 1),
        (54, 'Nike Air Max men''s running shoes, white, size 10', '2026-10-13', 14, 3, 2, 1),
        (55, 'Adidas Ultraboost women''s sneakers, black, size 8', '2026-10-15', 14, 3, 4, 1),
        (56, 'Golden Goose women''s leather sneakers, size 38, tags attached', '2026-10-18', 14, 4, 1, 1),
        (57, 'Converse Chuck Taylor high tops, black, size 9, tags attached', '2026-10-20', 14, 3, 1, 1),
        (58, 'Timberland men''s 6-inch waterproof boots, wheat, size 10', '2026-10-22', 15, 3, 3, 1),
        (59, 'Brash women''s ankle boots, brown, size 7', '2026-10-25', 15, 2, 3, 1),
        (60, 'Sam Edelman women''s leather riding boots, cognac, size 8', '2026-10-27', 15, 4, 2, 1),
        (61, 'Women''s rain boots, yellow, no label, size 7', '2026-10-01', 15, 1, 2, 1),
        (62, 'Tory Burch women''s Minnie ballet flats, black, size 7.5', '2026-10-03', 16, 4, 3, 1),
        (63, 'Universal Thread women''s ballet flats, nude, size 8', '2026-10-06', 16, 2, 2, 1),
        (64, 'Clarks women''s leather loafers, brown, size 8, tags attached', '2026-10-08', 16, 3, 1, 1),
        (65, 'Women''s slip-on flats, black, no label, size 9', '2026-10-10', 16, 1, 4, 1),
        (66, 'Steve Madden women''s heels, black, size 8', '2026-10-13', 17, 3, 2, 1),
        (67, 'Cole Haan men''s leather oxfords, brown, size 10', '2026-10-15', 17, 4, 3, 1),
        (68, 'Brash men''s dress shoes, black, size 11', '2026-10-17', 17, 2, 2, 1),
        (69, 'Nine West women''s pumps, nude, size 7, tags attached', '2026-10-20', 17, 3, 1, 1),
        (70, 'Old Navy women''s flip flops, navy, size 8', '2026-10-22', 18, 2, 4, 1),
        (71, 'Birkenstock Arizona sandals, brown, size 39', '2026-10-24', 18, 4, 2, 1),
        (72, 'Teva men''s sport sandals, black, size 11', '2026-10-27', 18, 3, 3, 1),
        (73, 'Women''s house slippers, gray, no label, size M', '2026-10-01', 18, 1, 2, 1),
        (74, 'Coach leather crossbody bag, brown', '2026-10-03', 19, 4, 2, 1),
        (75, 'Michael Kors Jet Set tote, black, light wear on handles', '2026-10-05', 19, 4, 4, 1),
        (76, 'Fossil leather shoulder bag, tan', '2026-10-08', 19, 3, 2, 1),
        (77, 'Mossimo canvas tote bag, beige, tags attached', '2026-10-10', 19, 2, 1, 1),
        (78, 'Ray-Ban Wayfarer sunglasses, black', '2026-10-12', 20, 4, 2, 1),
        (79, 'Oakley sport sunglasses, black', '2026-10-15', 20, 3, 3, 1),
        (80, 'Foster Grant women''s sunglasses, tortoise, tags attached', '2026-10-17', 20, 2, 1, 1),
        (81, 'Women''s oversized sunglasses, black, no label', '2026-10-19', 20, 1, 2, 1),
        (82, 'Levi''s men''s leather belt, brown, size 34', '2026-10-22', 21, 3, 3, 1),
        (83, 'A New Day women''s wool scarf, plaid', '2026-10-24', 21, 2, 2, 1),
        (84, 'Columbia knit winter hat, gray, tags attached', '2026-10-26', 21, 3, 1, 1),
        (85, 'Kate Spade leather wallet, pink', '2026-10-01', 21, 4, 3, 1),
        (86, 'Universal Thread women''s crossbody bag, black', '2026-10-30', 19, 2, 3, 1),
        (87, 'Patagonia women''s Better Sweater fleece jacket, gray, size M', '2026-10-30', 1, 3, 3, 1),
        (88, 'Loft women''s midi dress, black polka dot, size 6', '2026-10-30', 7, 3, 2, 1);

    INSERT INTO PRICING_DECISION (Decision_Id, Decision_Datetime, Decision_Reason, Decision_Final_Price, Decision_Tag_Number, Guideline_Id, Staff_Id, Item_Id) VALUES
        (1, '2026-10-03 09:13:00', NULL, 12.99, 'MP26-100001', 10, 17, 1),
        (2, '2026-10-05 09:26:00', NULL, 11.99, 'MP26-100002', 5, 29, 2),
        (3, '2026-10-07 09:39:00', NULL, 5.99, 'MP26-100003', 3, 11, 3),
        (4, '2026-10-10 09:52:00', NULL, 7.99, 'MP26-100004', 12, 23, 4),
        (5, '2026-10-12 10:05:00', 'Small moth hole near the left pocket', 43.99, 'MP26-100005', 30, 35, 5),
        (6, '2026-10-14 10:18:00', 'Down-filled parka, original retail over $900', 54.99, 'MP26-100006', 31, 16, 6),
        (7, '2026-10-17 10:31:00', NULL, 15.99, 'MP26-100007', 27, 28, 7),
        (8, '2026-10-19 10:44:00', NULL, 7.99, 'MP26-100008', 24, 10, 8),
        (9, '2026-10-21 10:57:00', 'Popular fit, consistently sells quickly', 11.99, 'MP26-100009', 42, 22, 9),
        (10, '2026-10-24 11:10:00', 'Frayed hem on both legs', 2.99, 'MP26-100010', 40, 34, 10),
        (11, '2026-10-26 11:23:00', NULL, 13.99, 'MP26-100011', 41, 15, 11),
        (12, '2026-10-28 11:36:00', NULL, 11.99, 'MP26-100012', 337, 27, 12),
        (13, '2026-10-02 11:49:00', NULL, 24.99, 'MP26-100013', 46, 9, 13),
        (14, '2026-10-05 12:02:00', NULL, 7.99, 'MP26-100014', 58, 21, 14),
        (15, '2026-10-07 12:15:00', NULL, 4.99, 'MP26-100015', 55, 33, 15),
        (16, '2026-10-09 12:28:00', 'Popular style, original retail over $90', 31.99, 'MP26-100016', 61, 14, 16),
        (17, '2026-10-12 12:41:00', NULL, 3.99, 'MP26-100017', 51, 26, 17),
        (18, '2026-10-14 12:54:00', NULL, 5.99, 'MP26-100018', 74, 8, 18),
        (19, '2026-10-16 13:07:00', NULL, 3.99, 'MP26-100019', 71, 20, 19),
        (20, '2026-10-19 13:20:00', NULL, 1.99, 'MP26-100020', 68, 31, 20),
        (21, '2026-10-21 13:33:00', NULL, 8.99, 'MP26-100021', 73, 13, 21),
        (22, '2026-10-23 13:46:00', NULL, 4.99, 'MP26-100022', 86, 25, 22),
        (23, '2026-10-26 13:59:00', NULL, 5.99, 'MP26-100023', 91, 7, 23),
        (24, '2026-10-28 14:12:00', NULL, 17.99, 'MP26-100024', 94, 18, 24),
        (25, '2026-10-02 14:25:00', NULL, 2.99, 'MP26-100025', 83, 30, 25),
        (26, '2026-10-04 14:38:00', NULL, 9.99, 'MP26-100026', 106, 12, 26),
        (27, '2026-10-07 14:51:00', 'Current-season style with original retail price tag of $128', 39.99, 'MP26-100027', 109, 24, 27),
        (28, '2026-10-09 15:04:00', NULL, 6.99, 'MP26-100028', 102, 6, 28),
        (29, '2026-10-11 15:17:00', NULL, 13.99, 'MP26-100029', 105, 17, 29),
        (30, '2026-10-14 15:30:00', NULL, 4.99, 'MP26-100030', 122, 29, 30),
        (31, '2026-10-16 15:43:00', NULL, 2.99, 'MP26-100031', 119, 11, 31),
        (32, '2026-10-18 15:56:00', NULL, 1.99, 'MP26-100032', 115, 23, 32),
        (33, '2026-10-21 09:09:00', NULL, 6.99, 'MP26-100033', 121, 35, 33),
        (34, '2026-10-23 09:22:00', NULL, 17.99, 'MP26-100034', 142, 16, 34),
        (35, '2026-10-25 09:35:00', NULL, 6.99, 'MP26-100035', 138, 28, 35),
        (36, '2026-10-28 09:48:00', NULL, 2.99, 'MP26-100036', 136, 10, 36),
        (37, '2026-10-02 10:01:00', NULL, 3.99, 'MP26-100037', 130, 22, 37),
        (38, '2026-10-04 10:14:00', NULL, 7.99, 'MP26-100038', 154, 34, 38),
        (39, '2026-10-06 10:27:00', NULL, 7.99, 'MP26-100039', 149, 15, 39),
        (40, '2026-10-09 10:40:00', 'Cashmere, higher value than standard designer sweaters', 23.99, 'MP26-100040', 158, 27, 40),
        (41, '2026-10-11 10:53:00', NULL, 2.99, 'MP26-100041', 148, 9, 41),
        (42, '2026-10-13 11:06:00', NULL, 5.99, 'MP26-100042', 171, 21, 42),
        (43, '2026-10-16 11:19:00', NULL, 4.99, 'MP26-100043', 166, 33, 43),
        (44, '2026-10-18 11:32:00', NULL, 9.99, 'MP26-100044', 169, 14, 44),
        (45, '2026-10-20 11:45:00', NULL, 2.99, 'MP26-100045', 163, 26, 45),
        (46, '2026-10-23 11:58:00', NULL, 8.99, 'MP26-100046', 186, 8, 46),
        (47, '2026-10-25 12:11:00', NULL, 7.99, 'MP26-100047', 187, 20, 47),
        (48, '2026-10-27 12:24:00', 'Broken zipper pull', 2.99, 'MP26-100048', 184, 31, 48),
        (49, '2026-10-01 12:37:00', NULL, 22.99, 'MP26-100049', 190, 13, 49),
        (50, '2026-10-04 12:50:00', NULL, 14.99, 'MP26-100050', 202, 25, 50),
        (51, '2026-10-06 13:03:00', 'Wool blazer, original retail over $400', 45.99, 'MP26-100051', 206, 7, 51),
        (52, '2026-10-08 13:16:00', NULL, 20.99, 'MP26-100052', 201, 18, 52),
        (53, '2026-10-11 13:29:00', NULL, 5.99, 'MP26-100053', 195, 30, 53),
        (54, '2026-10-13 13:42:00', NULL, 12.99, 'MP26-100054', 218, 12, 54),
        (55, '2026-10-15 13:55:00', 'Worn soles and creased toe box', 5.99, 'MP26-100055', 220, 24, 55),
        (56, '2026-10-18 14:08:00', NULL, 45.99, 'MP26-100056', 221, 6, 56),
        (57, '2026-10-20 14:21:00', NULL, 18.99, 'MP26-100057', 217, 17, 57),
        (58, '2026-10-22 14:34:00', 'Scuffs on both toes', 10.99, 'MP26-100058', 235, 29, 58),
        (59, '2026-10-25 14:47:00', NULL, 8.99, 'MP26-100059', 231, 11, 59),
        (60, '2026-10-27 15:00:00', NULL, 42.99, 'MP26-100060', 238, 23, 60),
        (61, '2026-10-01 15:13:00', NULL, 8.99, 'MP26-100061', 226, 35, 61),
        (62, '2026-10-03 15:26:00', 'Worn insoles', 15.99, 'MP26-100062', 255, 16, 62),
        (63, '2026-10-06 15:39:00', NULL, 5.99, 'MP26-100063', 246, 28, 63),
        (64, '2026-10-08 15:52:00', NULL, 12.99, 'MP26-100064', 249, 10, 64),
        (65, '2026-10-10 09:05:00', NULL, 2.99, 'MP26-100065', 244, 22, 65),
        (66, '2026-10-13 09:18:00', NULL, 10.99, 'MP26-100066', 266, 34, 66),
        (67, '2026-10-15 09:31:00', NULL, 21.99, 'MP26-100067', 271, 15, 67),
        (68, '2026-10-17 09:44:00', NULL, 7.99, 'MP26-100068', 262, 27, 68),
        (69, '2026-10-20 09:57:00', NULL, 15.99, 'MP26-100069', 265, 9, 69),
        (70, '2026-10-22 10:10:00', NULL, 2.99, 'MP26-100070', 280, 21, 70),
        (71, '2026-10-24 10:23:00', NULL, 14.99, 'MP26-100071', 286, 33, 71),
        (72, '2026-10-27 10:36:00', NULL, 4.99, 'MP26-100072', 283, 14, 72),
        (73, '2026-10-01 10:49:00', NULL, 2.99, 'MP26-100073', 274, 26, 73),
        (74, '2026-10-03 11:02:00', NULL, 29.99, 'MP26-100074', 302, 8, 74),
        (75, '2026-10-05 11:15:00', 'Scratches on hardware and corner wear', 12.99, 'MP26-100075', 304, 20, 75),
        (76, '2026-10-08 11:28:00', NULL, 11.99, 'MP26-100076', 298, 31, 76),
        (77, '2026-10-10 11:41:00', NULL, 10.99, 'MP26-100077', 293, 13, 77),
        (78, '2026-10-12 11:54:00', 'Authentic Ray-Ban, high resale demand', 22.99, 'MP26-100078', 318, 25, 78),
        (79, '2026-10-15 12:07:00', NULL, 5.99, 'MP26-100079', 315, 7, 79),
        (80, '2026-10-17 12:20:00', NULL, 6.99, 'MP26-100080', 309, 18, 80),
        (81, '2026-10-19 12:33:00', NULL, 3.99, 'MP26-100081', 306, 30, 81),
        (82, '2026-10-22 12:46:00', NULL, 3.99, 'MP26-100082', 331, 12, 82),
        (83, '2026-10-24 12:59:00', NULL, 3.99, 'MP26-100083', 326, 24, 83),
        (84, '2026-10-26 13:12:00', NULL, 6.99, 'MP26-100084', 329, 6, 84),
        (85, '2026-10-01 13:25:00', NULL, 9.99, 'MP26-100085', 335, 17, 85);

    -- PART 3. Optional privilege bootstrap (001).
    IF @gw_bootstrap_admin_username IS NOT NULL THEN
        INSERT INTO USER_MODULE_ACCESS (User_Id, Can_Manage_Users_Config, Granted_By_User_Id)
        SELECT u.User_Id, 1, NULL
        FROM USER_ACCOUNT u JOIN ADMINISTRATOR a ON a.Admin_Id = u.User_Id
        WHERE u.User_Username = @gw_bootstrap_admin_username
          AND u.User_Type = 'Administrator' AND u.User_Is_Active = 1;
        IF ROW_COUNT() <> 1 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Expected exactly one active administrator for bootstrap';
        END IF;
    END IF;

    -- PART 4. Optional legacy branch inference (010).
    -- Unlike the standalone migration, disabling this option is a normal no-op,
    -- not an error. The empty audit table is always part of the final schema.
    IF @gw_enable_legacy_branch_backfill = 1 THEN
        SET SESSION SQL_SAFE_UPDATES = 0;
        INSERT INTO GW_LEGACY_BRANCH_BACKFILL_AUDIT (Decision_Id, Staff_Id, Inferred_Branch_Id)
        SELECT d.Decision_Id, d.Staff_Id, ss.Branch_Id
        FROM PRICING_DECISION d JOIN STORE_STAFF ss ON ss.Staff_Id = d.Staff_Id
        JOIN BRANCH b ON b.Branch_Id = ss.Branch_Id
        WHERE d.Decision_Branch_Id IS NULL;

        UPDATE PRICING_DECISION d
        JOIN GW_LEGACY_BRANCH_BACKFILL_AUDIT a ON a.Decision_Id = d.Decision_Id
        JOIN BRANCH b ON b.Branch_Id = a.Inferred_Branch_Id
        SET d.Decision_Branch_Id = a.Inferred_Branch_Id
        WHERE d.Decision_Branch_Id IS NULL;
        SET SESSION SQL_SAFE_UPDATES = v_safe_updates;
    END IF;

    -- PART 5. Integrity/seed verification before committing data.
    IF (SELECT COUNT(*) FROM `USER_ACCOUNT`) <> 35
       OR (SELECT COUNT(*) FROM `BRANCH`) <> 1
       OR (SELECT COUNT(*) FROM `ITEM_TYPE`) <> 8
       OR (SELECT COUNT(*) FROM `CATEGORY`) <> 67
       OR (SELECT COUNT(*) FROM `BRAND`) <> 4
       OR (SELECT COUNT(*) FROM `ITEM_CONDITION`) <> 4
       OR (SELECT COUNT(*) FROM `ADMINISTRATOR`) <> 5
       OR (SELECT COUNT(*) FROM `STORE_STAFF`) <> 30
       OR (SELECT COUNT(*) FROM `ITEM`) <> 88
       OR (SELECT COUNT(*) FROM `PRICING_GUIDELINE`) <> 337
       OR (SELECT COUNT(*) FROM `PRICING_DECISION`) <> 85
       OR (SELECT COUNT(*) FROM `USER_PASSWORD_STATE`) <> 0
       OR (SELECT COUNT(*) FROM `USER_PASSWORD_TOKEN`) <> 0
       OR (SELECT COUNT(*) FROM `MASTER_DATA_AUDIT`) <> 0
       OR (SELECT COUNT(*) FROM USER_MODULE_ACCESS) <> IF(@gw_bootstrap_admin_username IS NULL,0,1)
       OR (SELECT COUNT(*) FROM GW_LEGACY_BRANCH_BACKFILL_AUDIT) <> IF(@gw_enable_legacy_branch_backfill=1,85,0)
       OR (SELECT COUNT(*) FROM PRICING_DECISION WHERE Decision_Branch_Id IS NULL) <> IF(@gw_enable_legacy_branch_backfill=1,0,85)
       OR (SELECT COUNT(*) FROM PRICING_GUIDELINE WHERE Guideline_Is_Active=1) <> 336
       OR (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_TYPE='BASE TABLE') <> 16 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Unexpected schema or sample row counts; seed transaction rolled back';
    END IF;
    IF EXISTS (
        SELECT 1 FROM PRICING_DECISION d
        JOIN ITEM i ON i.Item_Id=d.Item_Id
        JOIN PRICING_GUIDELINE g ON g.Guideline_Id=d.Guideline_Id
        WHERE i.Item_Type_Id<>g.Item_Type_Id OR i.Category_Id<>g.Category_Id
           OR i.Brand_Id<>g.Brand_Id OR i.Condition_Id<>g.Condition_Id
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sample item and pricing guideline attributes mismatch';
    END IF;
    IF EXISTS (
        SELECT 1 FROM PRICING_GUIDELINE WHERE Guideline_Is_Active=1
        GROUP BY Item_Type_Id, Category_Id, Brand_Id, Condition_Id HAVING COUNT(*)>1
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Duplicate active sample guidelines';
    END IF;
    COMMIT;

    -- PART 6. Installation evidence. Success is emitted only after COMMIT.
    SELECT 'INSTALLATION COMPLETE' AS Installation_Status, DATABASE() AS Selected_Schema,
           @gw_enable_legacy_branch_backfill AS Legacy_Backfill_Enabled,
           @gw_bootstrap_admin_username AS Bootstrap_Admin;
    SELECT 'USER_ACCOUNT' AS Table_Name, COUNT(*) AS Row_Count FROM `USER_ACCOUNT`
    UNION ALL SELECT 'BRANCH' AS Table_Name, COUNT(*) AS Row_Count FROM `BRANCH`
    UNION ALL SELECT 'ITEM_TYPE' AS Table_Name, COUNT(*) AS Row_Count FROM `ITEM_TYPE`
    UNION ALL SELECT 'CATEGORY' AS Table_Name, COUNT(*) AS Row_Count FROM `CATEGORY`
    UNION ALL SELECT 'BRAND' AS Table_Name, COUNT(*) AS Row_Count FROM `BRAND`
    UNION ALL SELECT 'ITEM_CONDITION' AS Table_Name, COUNT(*) AS Row_Count FROM `ITEM_CONDITION`
    UNION ALL SELECT 'ADMINISTRATOR' AS Table_Name, COUNT(*) AS Row_Count FROM `ADMINISTRATOR`
    UNION ALL SELECT 'STORE_STAFF' AS Table_Name, COUNT(*) AS Row_Count FROM `STORE_STAFF`
    UNION ALL SELECT 'ITEM' AS Table_Name, COUNT(*) AS Row_Count FROM `ITEM`
    UNION ALL SELECT 'PRICING_GUIDELINE' AS Table_Name, COUNT(*) AS Row_Count FROM `PRICING_GUIDELINE`
    UNION ALL SELECT 'PRICING_DECISION' AS Table_Name, COUNT(*) AS Row_Count FROM `PRICING_DECISION`
    UNION ALL SELECT 'USER_MODULE_ACCESS' AS Table_Name, COUNT(*) AS Row_Count FROM `USER_MODULE_ACCESS`
    UNION ALL SELECT 'USER_PASSWORD_STATE' AS Table_Name, COUNT(*) AS Row_Count FROM `USER_PASSWORD_STATE`
    UNION ALL SELECT 'USER_PASSWORD_TOKEN' AS Table_Name, COUNT(*) AS Row_Count FROM `USER_PASSWORD_TOKEN`
    UNION ALL SELECT 'MASTER_DATA_AUDIT' AS Table_Name, COUNT(*) AS Row_Count FROM `MASTER_DATA_AUDIT`
    UNION ALL SELECT 'GW_LEGACY_BRANCH_BACKFILL_AUDIT' AS Table_Name, COUNT(*) AS Row_Count FROM `GW_LEGACY_BRANCH_BACKFILL_AUDIT`;
    SELECT COUNT(*) AS Unknown_Historical_Branch_Count
        FROM PRICING_DECISION WHERE Decision_Branch_Id IS NULL;
    SELECT COUNT(*) AS Active_Guidelines FROM PRICING_GUIDELINE WHERE Guideline_Is_Active=1;
END$$
DELIMITER ;

CALL gw_install_consolidated_g3_20261203();
DROP PROCEDURE gw_install_consolidated_g3_20261203;

-- ============================================================================
-- OPTIONAL REFERENCE QUERIES FROM THE ORIGINAL G3 SCRIPT (not auto-executed).
-- Q4 in particular describes CURRENT staff assignment, not historical snapshots.
-- These examples are preserved for reference, not a replacement for app reports.
-- ============================================================================
-- # Q1. Price lookup: suggested price for a name-brand jacket in like-new condition
-- SELECT g.Guideline_Id, t.Item_Type_Name, c.Category_Name, b.Brand_Name, ic.Condition_Name,
--        g.Guideline_Suggested_Price
-- FROM PRICING_GUIDELINE g
-- JOIN ITEM_TYPE t       ON g.Item_Type_Id = t.Item_Type_Id
-- JOIN CATEGORY c        ON g.Category_Id = c.Category_Id
-- JOIN BRAND b           ON g.Brand_Id = b.Brand_Id
-- JOIN ITEM_CONDITION ic ON g.Condition_Id = ic.Condition_Id
-- WHERE t.Item_Type_Name = 'Clothing'
--   AND c.Category_Name = 'Jackets'
--   AND b.Brand_Name = 'Name brand'
--   AND ic.Condition_Name = 'Like new'
--   AND g.Guideline_Is_Active = TRUE;
-- 
-- # Q2. Pricing activity report: which categories are priced most often
-- SELECT c.Category_Name, COUNT(*) AS Times_Priced, ROUND(AVG(d.Decision_Final_Price), 2) AS Avg_Final_Price
-- FROM PRICING_DECISION d
-- JOIN ITEM i     ON d.Item_Id = i.Item_Id
-- JOIN CATEGORY c ON i.Category_Id = c.Category_Id
-- GROUP BY c.Category_Name
-- ORDER BY Times_Priced DESC;
-- 
-- # Q3. Decisions where staff changed the suggested price, with the reason
-- SELECT d.Decision_Id, i.Item_Description, g.Guideline_Suggested_Price, d.Decision_Final_Price,
--        d.Decision_Final_Price - g.Guideline_Suggested_Price AS Difference, d.Decision_Reason,
--        CONCAT(u.User_First_Name, ' ', u.User_Last_Name) AS Store_Staff
-- FROM PRICING_DECISION d
-- JOIN PRICING_GUIDELINE g ON d.Guideline_Id = g.Guideline_Id
-- JOIN ITEM i              ON d.Item_Id = i.Item_Id
-- JOIN USER_ACCOUNT u      ON d.Staff_Id = u.User_Id
-- WHERE d.Decision_Final_Price <> g.Guideline_Suggested_Price
-- ORDER BY ABS(d.Decision_Final_Price - g.Guideline_Suggested_Price) DESC;
-- 
-- # Q4. Number of items priced by each active staff member
-- SELECT CONCAT(u.User_First_Name, ' ', u.User_Last_Name) AS Store_Staff, br.Branch_Name,
--        COUNT(d.Decision_Id) AS Items_Priced
-- FROM STORE_STAFF s
-- JOIN USER_ACCOUNT u ON s.Staff_Id = u.User_Id
-- JOIN BRANCH br      ON s.Branch_Id = br.Branch_Id
-- LEFT JOIN PRICING_DECISION d ON d.Staff_Id = s.Staff_Id
-- WHERE u.User_Is_Active = TRUE
-- GROUP BY u.User_Id, u.User_First_Name, u.User_Last_Name, br.Branch_Name
-- ORDER BY Items_Priced DESC;
-- 
-- # Q5. Find an item by its tag number (for example, when a tag falls off)
-- SELECT d.Decision_Tag_Number, i.Item_Description, d.Decision_Final_Price, d.Decision_Datetime
-- FROM PRICING_DECISION d
-- JOIN ITEM i ON d.Item_Id = i.Item_Id
-- WHERE d.Decision_Tag_Number = 'MP26-100005';
-- 
-- # Q6. Items received but not priced yet
-- SELECT i.Item_Id, i.Item_Description, i.Item_Received_Date
-- FROM ITEM i
-- LEFT JOIN PRICING_DECISION d ON d.Item_Id = i.Item_Id
-- WHERE d.Decision_Id IS NULL;
-- 
-- # Q7. Guideline price history: old and new guideline for the same combination
-- SELECT g.Guideline_Id, c.Category_Name, b.Brand_Name, ic.Condition_Name, g.Guideline_Suggested_Price,
--        g.Guideline_Is_Active, g.Guideline_Last_Updated,
--        CONCAT(u.User_First_Name, ' ', u.User_Last_Name) AS Updated_By
-- FROM PRICING_GUIDELINE g
-- JOIN CATEGORY c        ON g.Category_Id = c.Category_Id
-- JOIN BRAND b           ON g.Brand_Id = b.Brand_Id
-- JOIN ITEM_CONDITION ic ON g.Condition_Id = ic.Condition_Id
-- JOIN USER_ACCOUNT u    ON g.Admin_Id = u.User_Id
-- WHERE (g.Category_Id, g.Brand_Id, g.Condition_Id) IN
--       (SELECT Category_Id, Brand_Id, Condition_Id FROM PRICING_GUIDELINE
--        GROUP BY Category_Id, Brand_Id, Condition_Id, Item_Type_Id HAVING COUNT(*) > 1)
-- ORDER BY g.Guideline_Last_Updated;
