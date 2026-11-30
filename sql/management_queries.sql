-- SQL source of truth for management reads and writes. All values are bound parameters.
-- query: auth_user_by_email
SELECT user_id, full_name, email, password_hash, role, is_active
FROM users
WHERE email = :email
LIMIT 1

-- query: create_admin
INSERT INTO users (full_name, email, password_hash, role)
VALUES (:full_name, :email, :password_hash, 'admin')

-- query: user_set_password
UPDATE users
SET password_hash = :password_hash
WHERE email = :email AND is_active = TRUE

-- query: dashboard_admin_metrics
SELECT
    (SELECT COUNT(*) FROM students) AS students,
    (SELECT COUNT(*) FROM faculty) AS faculty,
    (SELECT COUNT(*) FROM subjects) AS subjects,
    (SELECT COUNT(*) FROM enrollments WHERE status = 'active') AS active_enrollments,
    (SELECT COUNT(DISTINCT term) FROM enrollments) AS terms

-- query: dashboard_faculty_metrics
SELECT f.faculty_id, COUNT(DISTINCT s.subject_id) AS subjects,
       COUNT(DISTINCT CASE WHEN e.status = 'active' THEN e.student_id END) AS active_students
FROM faculty AS f
LEFT JOIN subjects AS s ON s.faculty_id = f.faculty_id
LEFT JOIN enrollments AS e ON e.subject_id = s.subject_id
WHERE f.user_id = :user_id
GROUP BY f.faculty_id

-- query: dashboard_student_profile
SELECT s.student_id, s.student_number, s.program, s.academic_year,
       u.full_name, u.email
FROM students AS s
INNER JOIN users AS u ON u.user_id = s.user_id
WHERE s.user_id = :user_id
LIMIT 1

-- query: dashboard_student_subjects
SELECT sub.subject_code, sub.name AS subject_name, sub.semester,
       e.term, e.status, fu.full_name AS faculty_name
FROM enrollments AS e
INNER JOIN subjects AS sub ON sub.subject_id = e.subject_id
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
INNER JOIN users AS fu ON fu.user_id = f.user_id
WHERE e.student_id = :student_id
ORDER BY e.term DESC, sub.semester, sub.subject_code

-- query: student_list
SELECT s.student_id, s.student_number, s.program, s.academic_year,
       u.user_id, u.full_name, u.email,
       COUNT(DISTINCT e.enrollment_id) AS enrollment_count
FROM students AS s
INNER JOIN users AS u ON u.user_id = s.user_id
LEFT JOIN enrollments AS e ON e.student_id = s.student_id
WHERE (:search = ''
       OR u.full_name LIKE CONCAT('%', :search, '%')
       OR u.email LIKE CONCAT('%', :search, '%')
       OR s.student_number LIKE CONCAT('%', :search, '%')
       OR s.program LIKE CONCAT('%', :search, '%'))
GROUP BY s.student_id, s.student_number, s.program, s.academic_year,
         u.user_id, u.full_name, u.email
ORDER BY s.student_number ASC

-- query: student_detail
SELECT s.student_id, s.student_number, s.program, s.academic_year,
       u.user_id, u.full_name, u.email
FROM students AS s
INNER JOIN users AS u ON u.user_id = s.user_id
WHERE s.student_id = :student_id
LIMIT 1

-- query: student_insert_user
INSERT INTO users (full_name, email, password_hash, role)
VALUES (:full_name, :email, :password_hash, 'student')

-- query: student_insert_profile
INSERT INTO students (user_id, student_number, program, academic_year)
VALUES (:user_id, :student_number, :program, :academic_year)

-- query: student_update_user
UPDATE users
SET full_name = :full_name,
    email = :email,
    password_hash = COALESCE(:password_hash, password_hash)
WHERE user_id = :user_id AND role = 'student'

-- query: student_update_profile
UPDATE students
SET student_number = :student_number,
    program = :program,
    academic_year = :academic_year
WHERE student_id = :student_id

-- query: student_enrollment_count
SELECT COUNT(*) AS total FROM enrollments WHERE student_id = :student_id

-- query: student_delete_profile
DELETE FROM students WHERE student_id = :student_id

-- query: user_delete
DELETE FROM users WHERE user_id = :user_id

-- query: faculty_list
SELECT f.faculty_id, f.employee_number, f.department,
       u.user_id, u.full_name, u.email,
       COUNT(DISTINCT s.subject_id) AS subject_count
FROM faculty AS f
INNER JOIN users AS u ON u.user_id = f.user_id
LEFT JOIN subjects AS s ON s.faculty_id = f.faculty_id
WHERE (:search = ''
       OR u.full_name LIKE CONCAT('%', :search, '%')
       OR u.email LIKE CONCAT('%', :search, '%')
       OR f.employee_number LIKE CONCAT('%', :search, '%')
       OR f.department LIKE CONCAT('%', :search, '%'))
GROUP BY f.faculty_id, f.employee_number, f.department,
         u.user_id, u.full_name, u.email
ORDER BY f.employee_number ASC

-- query: faculty_detail
SELECT f.faculty_id, f.employee_number, f.department,
       u.user_id, u.full_name, u.email
FROM faculty AS f
INNER JOIN users AS u ON u.user_id = f.user_id
WHERE f.faculty_id = :faculty_id
LIMIT 1

-- query: faculty_insert_user
INSERT INTO users (full_name, email, password_hash, role)
VALUES (:full_name, :email, :password_hash, 'faculty')

-- query: faculty_insert_profile
INSERT INTO faculty (user_id, employee_number, department)
VALUES (:user_id, :employee_number, :department)

-- query: faculty_update_user
UPDATE users
SET full_name = :full_name,
    email = :email,
    password_hash = COALESCE(:password_hash, password_hash)
WHERE user_id = :user_id AND role = 'faculty'

-- query: faculty_update_profile
UPDATE faculty
SET employee_number = :employee_number,
    department = :department
WHERE faculty_id = :faculty_id

-- query: faculty_subject_count
SELECT COUNT(*) AS total FROM subjects WHERE faculty_id = :faculty_id

-- query: faculty_delete_profile
DELETE FROM faculty WHERE faculty_id = :faculty_id

-- query: faculty_choices
SELECT f.faculty_id, f.employee_number, u.full_name
FROM faculty AS f
INNER JOIN users AS u ON u.user_id = f.user_id
ORDER BY u.full_name, f.employee_number

-- query: subject_list
SELECT sub.subject_id, sub.subject_code, sub.name, sub.credits,
       sub.semester, sub.faculty_id, f.employee_number,
       u.full_name AS faculty_name,
       COUNT(DISTINCT e.enrollment_id) AS enrollment_count
FROM subjects AS sub
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
INNER JOIN users AS u ON u.user_id = f.user_id
LEFT JOIN enrollments AS e ON e.subject_id = sub.subject_id
WHERE (:search = ''
       OR sub.subject_code LIKE CONCAT('%', :search, '%')
       OR sub.name LIKE CONCAT('%', :search, '%')
       OR u.full_name LIKE CONCAT('%', :search, '%'))
  AND (:semester IS NULL OR sub.semester = :semester)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
GROUP BY sub.subject_id, sub.subject_code, sub.name, sub.credits,
         sub.semester, sub.faculty_id, f.employee_number, u.full_name
ORDER BY sub.semester, sub.subject_code

-- query: subject_detail
SELECT subject_id, subject_code, name, credits, semester, faculty_id
FROM subjects
WHERE subject_id = :subject_id
LIMIT 1

-- query: subject_insert
INSERT INTO subjects (subject_code, name, credits, semester, faculty_id)
VALUES (:subject_code, :name, :credits, :semester, :faculty_id)

-- query: subject_update
UPDATE subjects
SET subject_code = :subject_code,
    name = :name,
    credits = :credits,
    semester = :semester,
    faculty_id = :faculty_id
WHERE subject_id = :subject_id

-- query: student_choices
SELECT s.student_id, s.student_number, u.full_name
FROM students AS s
INNER JOIN users AS u ON u.user_id = s.user_id
ORDER BY u.full_name, s.student_number

-- query: subject_choices
SELECT subject_id, subject_code, name, semester
FROM subjects
ORDER BY semester, subject_code

-- query: enrollment_list
SELECT e.enrollment_id, e.term, e.enrollment_date, e.status,
       s.student_number, su.full_name AS student_name,
       sub.subject_code, sub.name AS subject_name, sub.semester,
       fu.full_name AS faculty_name
FROM enrollments AS e
INNER JOIN students AS s ON s.student_id = e.student_id
INNER JOIN users AS su ON su.user_id = s.user_id
INNER JOIN subjects AS sub ON sub.subject_id = e.subject_id
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
INNER JOIN users AS fu ON fu.user_id = f.user_id
WHERE (:search = ''
       OR su.full_name LIKE CONCAT('%', :search, '%')
       OR s.student_number LIKE CONCAT('%', :search, '%')
       OR sub.subject_code LIKE CONCAT('%', :search, '%')
       OR e.term LIKE CONCAT('%', :search, '%'))
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
ORDER BY e.term DESC, sub.subject_code, s.student_number

-- query: enrollment_insert
INSERT INTO enrollments (student_id, subject_id, term, status)
VALUES (:student_id, :subject_id, :term, 'active')

-- query: enrollment_attendance_count
SELECT COUNT(*) AS total
FROM attendance
WHERE enrollment_id = :enrollment_id

-- query: enrollment_detail
SELECT enrollment_id, student_id, subject_id, term
FROM enrollments
WHERE enrollment_id = :enrollment_id
LIMIT 1

-- query: enrollment_delete
DELETE FROM enrollments WHERE enrollment_id = :enrollment_id
