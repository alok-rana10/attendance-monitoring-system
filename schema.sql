CREATE DATABASE IF NOT EXISTS student_attendance
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
USE student_attendance;

CREATE TABLE users (
    user_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(254) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin', 'faculty', 'student') NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id),
    CONSTRAINT uq_users_email UNIQUE (email)
) ENGINE=InnoDB;

CREATE TABLE students (
    student_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    student_number VARCHAR(30) NOT NULL,
    program VARCHAR(100) NOT NULL,
    academic_year TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (student_id),
    CONSTRAINT uq_students_user UNIQUE (user_id),
    CONSTRAINT uq_students_student_number UNIQUE (student_number),
    CONSTRAINT ck_students_academic_year CHECK (academic_year BETWEEN 1 AND 8),
    CONSTRAINT fk_students_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE faculty (
    faculty_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    employee_number VARCHAR(30) NOT NULL,
    department VARCHAR(100) NOT NULL,
    PRIMARY KEY (faculty_id),
    CONSTRAINT uq_faculty_user UNIQUE (user_id),
    CONSTRAINT uq_faculty_employee_number UNIQUE (employee_number),
    CONSTRAINT fk_faculty_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE subjects (
    subject_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    subject_code VARCHAR(20) NOT NULL,
    name VARCHAR(120) NOT NULL,
    credits DECIMAL(3, 1) NOT NULL,
    semester TINYINT UNSIGNED NOT NULL,
    faculty_id BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (subject_id),
    CONSTRAINT uq_subjects_subject_code UNIQUE (subject_code),
    CONSTRAINT ck_subjects_credits CHECK (credits > 0 AND credits <= 30),
    CONSTRAINT ck_subjects_semester CHECK (semester BETWEEN 1 AND 8),
    KEY ix_subjects_faculty_id (faculty_id),
    CONSTRAINT fk_subjects_faculty FOREIGN KEY (faculty_id)
        REFERENCES faculty (faculty_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE enrollments (
    enrollment_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    student_id BIGINT UNSIGNED NOT NULL,
    subject_id BIGINT UNSIGNED NOT NULL,
    term VARCHAR(20) NOT NULL,
    enrollment_date DATE NOT NULL DEFAULT (CURRENT_DATE),
    status ENUM('active', 'completed', 'withdrawn') NOT NULL DEFAULT 'active',
    PRIMARY KEY (enrollment_id),
    CONSTRAINT uq_enrollments_student_subject_term
        UNIQUE (student_id, subject_id, term),
    KEY ix_enrollments_subject_status (subject_id, status),
    CONSTRAINT fk_enrollments_student FOREIGN KEY (student_id)
        REFERENCES students (student_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_enrollments_subject FOREIGN KEY (subject_id)
        REFERENCES subjects (subject_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE class_sessions (
    session_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    subject_id BIGINT UNSIGNED NOT NULL,
    session_date DATE NOT NULL,
    start_time TIME NOT NULL,
    duration_minutes SMALLINT UNSIGNED NOT NULL,
    topic VARCHAR(200),
    PRIMARY KEY (session_id),
    CONSTRAINT uq_class_sessions_subject_time
        UNIQUE (subject_id, session_date, start_time),
    CONSTRAINT ck_class_sessions_duration CHECK (duration_minutes BETWEEN 1 AND 600),
    CONSTRAINT fk_class_sessions_subject FOREIGN KEY (subject_id)
        REFERENCES subjects (subject_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE attendance (
    attendance_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    enrollment_id BIGINT UNSIGNED NOT NULL,
    session_id BIGINT UNSIGNED NOT NULL,
    status ENUM('present', 'absent', 'late', 'excused') NOT NULL,
    marked_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    notes VARCHAR(255),
    PRIMARY KEY (attendance_id),
    CONSTRAINT uq_attendance_enrollment_session
        UNIQUE (enrollment_id, session_id),
    KEY ix_attendance_session_status (session_id, status),
    CONSTRAINT fk_attendance_enrollment FOREIGN KEY (enrollment_id)
        REFERENCES enrollments (enrollment_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_attendance_session FOREIGN KEY (session_id)
        REFERENCES class_sessions (session_id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

DELIMITER $$
CREATE TRIGGER trg_attendance_subject_match_insert
BEFORE INSERT ON attendance
FOR EACH ROW
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM enrollments AS e
        JOIN class_sessions AS cs ON cs.subject_id = e.subject_id
        WHERE e.enrollment_id = NEW.enrollment_id
          AND cs.session_id = NEW.session_id
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Attendance enrollment and session must belong to the same subject';
    END IF;
END$$

CREATE TRIGGER trg_attendance_subject_match_update
BEFORE UPDATE ON attendance
FOR EACH ROW
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM enrollments AS e
        JOIN class_sessions AS cs ON cs.subject_id = e.subject_id
        WHERE e.enrollment_id = NEW.enrollment_id
          AND cs.session_id = NEW.session_id
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Attendance enrollment and session must belong to the same subject';
    END IF;
END$$

CREATE TRIGGER trg_enrollment_subject_match_update
BEFORE UPDATE ON enrollments
FOR EACH ROW
BEGIN
    IF EXISTS (
        SELECT 1
        FROM attendance AS a
        JOIN class_sessions AS cs ON cs.session_id = a.session_id
        WHERE a.enrollment_id = NEW.enrollment_id
          AND cs.subject_id <> NEW.subject_id
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Enrollment subject cannot conflict with existing attendance sessions';
    END IF;
END$$

CREATE TRIGGER trg_class_session_subject_match_update
BEFORE UPDATE ON class_sessions
FOR EACH ROW
BEGIN
    IF EXISTS (
        SELECT 1
        FROM attendance AS a
        JOIN enrollments AS e ON e.enrollment_id = a.enrollment_id
        WHERE a.session_id = NEW.session_id
          AND e.subject_id <> NEW.subject_id
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Class session subject cannot conflict with existing attendance enrollments';
    END IF;
END$$

CREATE TRIGGER trg_students_role_insert
BEFORE INSERT ON students
FOR EACH ROW
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM users
        WHERE user_id = NEW.user_id AND role = 'student'
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Student profile must reference a student account';
    END IF;
END$$

CREATE TRIGGER trg_students_role_update
BEFORE UPDATE ON students
FOR EACH ROW
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM users
        WHERE user_id = NEW.user_id AND role = 'student'
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Student profile must reference a student account';
    END IF;
END$$

CREATE TRIGGER trg_faculty_role_insert
BEFORE INSERT ON faculty
FOR EACH ROW
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM users
        WHERE user_id = NEW.user_id AND role = 'faculty'
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Faculty profile must reference a faculty account';
    END IF;
END$$

CREATE TRIGGER trg_faculty_role_update
BEFORE UPDATE ON faculty
FOR EACH ROW
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM users
        WHERE user_id = NEW.user_id AND role = 'faculty'
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Faculty profile must reference a faculty account';
    END IF;
END$$

CREATE TRIGGER trg_users_role_profile_update
BEFORE UPDATE ON users
FOR EACH ROW
BEGIN
    IF NEW.role <> OLD.role AND (
        (NEW.role <> 'student' AND EXISTS (
            SELECT 1 FROM students WHERE user_id = OLD.user_id
        ))
        OR
        (NEW.role <> 'faculty' AND EXISTS (
            SELECT 1 FROM faculty WHERE user_id = OLD.user_id
        ))
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Account role cannot conflict with its existing profile';
    END IF;
END$$
DELIMITER ;

CREATE OR REPLACE VIEW v_student_subject_attendance AS
SELECT
    e.enrollment_id,
    e.student_id,
    e.subject_id,
    e.term,
    e.status AS enrollment_status,
    e.enrollment_date,
    COUNT(cs.session_id) AS total_classes,
    COALESCE(SUM(CASE
        WHEN a.status IN ('present', 'late') THEN 1 ELSE 0
    END), 0) AS attended_classes,
    COALESCE(SUM(CASE
        WHEN a.status = 'absent'
          OR (cs.session_id IS NOT NULL AND a.attendance_id IS NULL)
        THEN 1 ELSE 0
    END), 0) AS missed_classes,
    COALESCE(SUM(CASE
        WHEN a.status = 'excused' THEN 1 ELSE 0
    END), 0) AS excused_classes,
    COALESCE(SUM(CASE
        WHEN cs.session_id IS NOT NULL AND a.attendance_id IS NULL
        THEN 1 ELSE 0
    END), 0) AS unmarked_classes,
    COALESCE(SUM(CASE
        WHEN cs.session_id IS NOT NULL AND (a.status IS NULL OR a.status <> 'excused')
        THEN 1 ELSE 0
    END), 0) AS effective_classes
FROM enrollments AS e
LEFT JOIN class_sessions AS cs
    ON cs.subject_id = e.subject_id
   AND cs.session_date >= e.enrollment_date
   AND (
       cs.session_date < CURRENT_DATE
       OR (cs.session_date = CURRENT_DATE AND cs.start_time <= CURRENT_TIME)
   )
LEFT JOIN attendance AS a
    ON a.enrollment_id = e.enrollment_id
   AND a.session_id = cs.session_id
GROUP BY
    e.enrollment_id,
    e.student_id,
    e.subject_id,
    e.term,
    e.status,
    e.enrollment_date;
