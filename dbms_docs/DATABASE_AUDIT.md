# Database and security audit

## Database design and integrity

- **Entities and relationships:** seven normalized InnoDB tables model users, student/faculty profiles, subjects, enrollments, class sessions, and attendance. Enrollment resolves the student-subject many-to-many relation; attendance relates an enrollment to one scheduled class session. See [ER_DIAGRAM.md](ER_DIAGRAM.md) and [RELATIONSHIPS.md](RELATIONSHIPS.md).
- **Keys and constraints:** all base tables have primary keys. Business uniqueness covers email, student number, faculty employee number, subject code, enrollment per student/subject/term, a subject/session start, and attendance per enrollment/session. Required values are `NOT NULL`; roles/statuses use enums; academic year, semester, credits, and duration have range checks.
- **Foreign keys:** profile-to-user and all academic links have explicit foreign keys. Most history deletions are restricted; session deletion deliberately cascades its attendance rows. Foreign-key indexes are explicit or supplied by a supporting unique/secondary index/MySQL requirement.
- **Cross-table consistency:** independent foreign keys alone cannot guarantee that an attendance enrollment and session belong to the same subject. Four triggers enforce insert/update consistency. Five additional triggers bind student/faculty profiles to the corresponding user role and prevent later role changes that contradict a profile. The Alembic integrity revision installs these triggers for older databases and skips names already present in fresh installs.
- **Normalization and duplication:** source facts are stored once; display names, subject labels, percentages, and shortage flags are joined/calculated, not copied onto each attendance record. 1NF/2NF/3NF reasoning is detailed in [NORMALIZATION.md](NORMALIZATION.md).

## Query efficiency and transactions

- Query catalogs use parameter binding and join on primary/unique keys. Subject/date range access uses the leading columns of the class-session unique index; attendance joins use the enrollment/session unique index.
- Optional filters use reusable predicates and text search uses leading-wildcard `LIKE`; these can reduce index selectivity at scale. Query plans have not been observed with `EXPLAIN ANALYZE` because local MySQL authentication failed. Performance recommendations in [SCHEMA.md](SCHEMA.md) are therefore schema/query review, not measured claims.
- Student/faculty profile creation and deletion issue multiple statements within a single SQLAlchemy session and commit once. Caught integrity failures explicitly roll back; a regression test verifies a failed second profile insert does not commit the first account insert. Alembic runs revisions in its transaction context. MySQL may implicitly commit certain DDL statements.
- No stored procedure is justified by the current operations: using both a procedure and Flask transaction logic would duplicate behavior. Triggers are used only for invariants that must also hold for direct database writes.

## Security review

- Authentication hashes passwords; Flask-Login sessions, role decorators, CSRF, validated forms, bound SQL parameters, and safe post-login redirect handling are present.
- Report query scoping is enforced using the signed-in student's ID or faculty user ID, not only client-provided filter values. CSV exports reuse report filters and scope, neutralize formula-leading text, and disable caching.
- `.env` is ignored by Git; `.env.example` contains placeholders and now disables debug by default. Application debug behavior in a user's private `.env` remains locally configurable. Session cookies are HttpOnly and SameSite=Lax; `SESSION_COOKIE_SECURE=1` is required behind HTTPS.
- Remaining production risks: no login rate limiting, no centralized security audit log, and no deployment-level HTTPS/CSP configuration. Sample credentials are intentionally public demo values and must not be used with real student data.

## Verification and limitations

- Automated tests verify query catalogs compile with the SQLAlchemy MySQL dialect, key constraints are represented in SQLAlchemy metadata, report scopes/filters are applied, CSV output is generated, and schema/migration trigger declarations exist.
- A MySQL dialect compile is not a MySQL execution test. The configured local root login returned MySQL `ERROR 1045`; consequently table DDL, triggers, view, migration execution, query plans, and live reports were not validated against the server.
- There is no attendance-entry or scheduled-session management route in this project version. The sample SQL contains marks for demonstrating analytics; attendance-recording route behavior cannot be tested until that workflow is approved and implemented.
