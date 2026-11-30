# Normalization analysis

The project schema is designed in 3NF for the current modeled facts. A relational design cannot be proven normalized solely by naming tables; the following dependencies and update anomalies were considered.

## 1NF

- Each field contains one scalar value (for example one email, term, status, or session start time).
- Repeating student-subject registrations and class attendance are represented as rows rather than list-valued columns.
- Every base table has a primary key; the view is derived and is not an update-storage table.

## 2NF

- Every base table uses a single-column surrogate primary key, so each non-key attribute depends on the full primary key.
- Composite business rules are represented as unique constraints: enrollment `(student_id, subject_id, term)`, scheduled session `(subject_id, session_date, start_time)`, and attendance `(enrollment_id, session_id)`.
- Enrollment term/status belongs to the student-subject registration; attendance status belongs to the enrollment/session event. Neither is copied to another table.

## 3NF

- User identity, email, password hash, and role are stored in `users`; student-specific and faculty-specific attributes are stored separately in `students` and `faculty`.
- Subject catalogue data and faculty assignment are stored in `subjects`; scheduled time/topic are in `class_sessions`.
- Attendance records refer to enrollment and session keys instead of repeating student, subject, and faculty names. These descriptions are obtained with joins.
- The attendance percentage, shortage status, and dashboard metrics are calculated from attendance facts by SQL view/query and Python calculation logic; they are not duplicated as stored, manually updated columns.

## Update-anomaly prevention and caveats

Separating profiles prevents a student's email/name from diverging between account and academic data. Separating enrollment and attendance prevents repeated student/subject details on each class mark. Unique constraints prevent duplicate registrations, sessions, and attendance marks.

The schema permits an account with no student/faculty profile (for example an administrator) but triggers enforce the matching role when a student/faculty profile exists. A person who is both student and faculty would require a deliberate multi-role model rather than bypassing these constraints. Historical attendance counts follow the defined scheduled-session/enrollment rules; the view is computed at query time and reflects source record changes immediately.
