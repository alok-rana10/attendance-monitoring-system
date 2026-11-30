# Schema, constraints, and indexes

The authoritative DDL is [`../schema.sql`](../schema.sql); SQLAlchemy mappings are in [`../app/models.py`](../app/models.py). All seven tables use InnoDB and unsigned auto-increment `BIGINT` primary keys.

| Table | Important columns | Keys and constraints | Index notes |
|---|---|---|---|
| `users` | `full_name`, `email`, `password_hash`, `role`, `is_active`, `created_at` | PK `user_id`; unique `email`; required identity, hash, and role; enum role domain | Unique email index supports login |
| `students` | `user_id`, `student_number`, `program`, `academic_year` | PK `student_id`; unique `user_id` and `student_number`; FK to users (`RESTRICT`); academic year 1–8 | Unique keys also support profile and student-number lookup |
| `faculty` | `user_id`, `employee_number`, `department` | PK `faculty_id`; unique `user_id` and employee number; FK to users (`RESTRICT`) | Unique keys support identity lookup |
| `subjects` | `subject_code`, `name`, `credits`, `semester`, `faculty_id` | PK `subject_id`; unique code; FK to faculty (`RESTRICT`); credits `>0` and `<=30`; semester 1–8 | `ix_subjects_faculty_id` supports faculty scope |
| `enrollments` | `student_id`, `subject_id`, `term`, `enrollment_date`, `status` | PK `enrollment_id`; unique `(student_id, subject_id, term)`; FKs to student and subject (`RESTRICT`); status enum | Unique student-first key; `ix_enrollments_subject_status` for subject/status reports; FK columns are indexed by MySQL where not already covered |
| `class_sessions` | `subject_id`, `session_date`, `start_time`, `duration_minutes`, `topic` | PK `session_id`; unique `(subject_id, session_date, start_time)`; FK to subject (`RESTRICT`); duration 1–600 minutes | Unique prefix supports subject/date schedule access |
| `attendance` | `enrollment_id`, `session_id`, `status`, `marked_at`, `notes` | PK `attendance_id`; unique `(enrollment_id, session_id)`; FK to enrollment (`RESTRICT`) and session (`CASCADE`); attendance status enum | Unique enrollment/session key supports report join; `ix_attendance_session_status` supports session/status lookup |

## View and trigger rules

- `v_student_subject_attendance` aggregates conducted sessions by enrollment. Present and late count as attended; absent and unmarked count as missed; excused counts are outside the effective attendance denominator. Today's session is conducted only after its start time.
- Four subject/session triggers ensure attendance enrollment and class session have the same subject and preserve that relationship when either referenced subject changes.
- Five role/profile triggers require student profiles to reference student accounts, faculty profiles to reference faculty accounts, and prohibit changing an account role away from an existing profile type.
- The Alembic integrity revision installs both trigger groups when absent, including for databases upgraded from earlier schema versions.
- `CHECK`, `UNIQUE`, and foreign-key constraints remain the final integrity barrier for application and direct SQL writes.

MySQL enforces these checks in MySQL 8.0.16+. The schema is designed against MySQL 8.0; other database dialects are not supported.

## Referential delete/update policy

Foreign keys use `ON UPDATE CASCADE`. User/profile, subject, enrollment, and attendance-enrollment relationships restrict deletes to preserve history. Deleting a class session cascades its attendance rows; this explicit policy is currently used for session cleanup. There is no session-delete UI.

## Audit observations

- `email`, student number, faculty employee number, subject code, student/subject/term enrollment, subject/session start, and enrollment/session attendance are unique.
- Standard B-tree indexes do not accelerate the directory/report filters written as `LIKE '%term%'`; those searches are appropriate for the small demo dataset. Consider prefix search or MySQL full-text indexing for a larger deployment.
- The unique class-session index begins with `(subject_id, session_date)` and supports subject-scoped range reads; the attendance unique index begins with `enrollment_id` and covers report joins.
- Several report statements use optional-filter predicates such as `(:student_id IS NULL OR student_id = :student_id)`. These keep one parameterized query reusable, but highly selective production workloads may benefit from separate query plans; validate with `EXPLAIN ANALYZE` on representative data before changing indexes.
- Real query plans (`EXPLAIN ANALYZE`) were not measured because a usable MySQL login was unavailable. Index suitability is reviewed from SQL predicates and DDL, not asserted from unobserved runtime plans.
