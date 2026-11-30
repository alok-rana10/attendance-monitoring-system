# Important SQL and DBMS examples

Executable, parameterized SQL is stored in [`../sql/management_queries.sql`](../sql/management_queries.sql), [`../sql/analytics_queries.sql`](../sql/analytics_queries.sql), and [`../sql/reports_queries.sql`](../sql/reports_queries.sql). The Flask app executes these statements using SQLAlchemy `text()` and bound values.

## Read, filtering, and joins

Student management performs a joined, filtered search with ordering and aggregate counts:

```sql
SELECT s.student_id, s.student_number, u.full_name,
       COUNT(DISTINCT e.enrollment_id) AS enrollment_count
FROM students AS s
INNER JOIN users AS u ON u.user_id = s.user_id
LEFT JOIN enrollments AS e ON e.student_id = s.student_id
WHERE (:search = ''
       OR u.full_name LIKE CONCAT('%', :search, '%')
       OR s.student_number LIKE CONCAT('%', :search, '%'))
GROUP BY s.student_id, s.student_number, u.full_name
ORDER BY s.student_number;
```

## Writes and transaction boundary

The named management statements demonstrate insert/update/delete. Creating a student performs the user insert and profile insert in the same SQLAlchemy session, then commits once. If either write fails, the request rolls back both; `tests/test_app_security.py` verifies rollback on a profile uniqueness error.

```sql
INSERT INTO users (full_name, email, password_hash, role)
VALUES (:full_name, :email, :password_hash, 'student');

INSERT INTO students (user_id, student_number, program, academic_year)
VALUES (:user_id, :student_number, :program, :academic_year);

UPDATE students SET program = :program WHERE student_id = :student_id;
DELETE FROM enrollments WHERE enrollment_id = :enrollment_id;
```

## Analytics view, aggregate, and shortage

`sql/analytics_queries.sql` defines `v_student_subject_attendance`, plus `GROUP BY`, `HAVING`, aggregate, `CASE`, join, and subquery examples. `sql/reports_queries.sql` defines date-range and subject/student-scoped queries. A shortage list applies the configured threshold in SQL and Python calculates recovery/forecast fields from the returned counts.

```sql
SELECT sub.subject_code,
       COUNT(DISTINCT v.enrollment_id) AS active_enrollments,
       SUM(v.attended_classes) AS attended_classes,
       SUM(v.missed_classes) AS missed_classes
FROM subjects AS sub
LEFT JOIN v_student_subject_attendance AS v
  ON v.subject_id = sub.subject_id
 AND v.enrollment_status = 'active'
GROUP BY sub.subject_id, sub.subject_code
HAVING COUNT(DISTINCT v.enrollment_id) > 0;
```

## Constraints, triggers, and migrations

- Unique and foreign-key constraints live in `schema.sql` and SQLAlchemy metadata.
- Four subject-consistency triggers protect the relation between enrollment and class session for attendance rows.
- Five role/profile triggers protect account-role and student/faculty profile consistency.
- Alembic migrations install the analytics view and role/profile triggers for existing databases; trigger migration checks existing trigger names to avoid duplicating triggers on a fresh schema.
- Migrations use Alembic's transaction context. MySQL DDL may have implicit-commit behavior depending on statement/server; do not assume every schema DDL statement can be rolled back like a row update.

## Stored procedures

No stored procedure is provided. There is no business operation here that benefits from duplicating the Flask transaction boundary inside a procedure. Triggers are limited to cross-table invariants that must also hold for direct SQL writes.
