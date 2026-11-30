USE student_attendance;

-- Demo accounts all use the password: DemoPassword123!
-- Replace these accounts and passwords before using a non-demo deployment.
INSERT INTO users (user_id, full_name, email, password_hash, role) VALUES
    (1, 'System Administrator', 'admin@example.edu', 'scrypt:32768:8:1$SMdYYURh9Zec0gW2$66182b81d85ebd57372318e0ebbbbc2a53a94c8bdc8986350209d1e6ff9d02e67089c652bce68d9f2c5710c7987cb5babecbf3989227c6030b6dad6fa674a782', 'admin'),
    (2, 'Morgan Faculty', 'morgan.faculty@example.edu', 'scrypt:32768:8:1$SMdYYURh9Zec0gW2$66182b81d85ebd57372318e0ebbbbc2a53a94c8bdc8986350209d1e6ff9d02e67089c652bce68d9f2c5710c7987cb5babecbf3989227c6030b6dad6fa674a782', 'faculty'),
    (3, 'Avery Student', 'avery.student@example.edu', 'scrypt:32768:8:1$SMdYYURh9Zec0gW2$66182b81d85ebd57372318e0ebbbbc2a53a94c8bdc8986350209d1e6ff9d02e67089c652bce68d9f2c5710c7987cb5babecbf3989227c6030b6dad6fa674a782', 'student'),
    (4, 'Jordan Student', 'jordan.student@example.edu', 'scrypt:32768:8:1$SMdYYURh9Zec0gW2$66182b81d85ebd57372318e0ebbbbc2a53a94c8bdc8986350209d1e6ff9d02e67089c652bce68d9f2c5710c7987cb5babecbf3989227c6030b6dad6fa674a782', 'student');

INSERT INTO faculty (faculty_id, user_id, employee_number, department) VALUES
    (1, 2, 'FAC-1001', 'Computer Science');

INSERT INTO students (student_id, user_id, student_number, program, academic_year) VALUES
    (1, 3, 'STU-2026-001', 'BSc Computer Science', 2),
    (2, 4, 'STU-2026-002', 'BSc Computer Science', 2);

INSERT INTO subjects (subject_id, subject_code, name, credits, semester, faculty_id) VALUES
    (1, 'DBMS201', 'Database Management Systems', 4.0, 3, 1);

INSERT INTO enrollments
    (enrollment_id, student_id, subject_id, term, enrollment_date, status)
VALUES
    (1, 1, 1, '2026-Fall', '2026-08-20', 'active'),
    (2, 2, 1, '2026-Fall', '2026-08-20', 'active');

INSERT INTO class_sessions
    (session_id, subject_id, session_date, start_time, duration_minutes, topic)
VALUES
    (1, 1, '2026-09-01', '09:00:00', 60, 'Relational database fundamentals'),
    (2, 1, '2026-12-01', '09:00:00', 60, 'Relational algebra'),
    (3, 1, '2026-12-03', '09:00:00', 60, 'SQL joins and aggregation'),
    (4, 1, '2026-12-05', '09:00:00', 60, 'Normalization workshop'),
    (5, 1, '2026-12-08', '09:00:00', 60, 'Database transactions');

INSERT INTO attendance (enrollment_id, session_id, status, notes) VALUES
    (1, 1, 'present', NULL),
    (2, 1, 'absent', 'Sample absence');
