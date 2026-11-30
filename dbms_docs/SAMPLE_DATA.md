# Sample database data

The executable demonstration dataset is maintained once in [`../sample_data.sql`](../sample_data.sql); run it after [`../schema.sql`](../schema.sql) when creating a fresh database. This document describes the sample without maintaining a second copy of insert statements.

| Entity | Demo rows |
|---|---|
| Users | One administrator, one faculty member, two students |
| Faculty | One Computer Science faculty profile |
| Subjects | `DBMS201`, Database Management Systems, semester 3 |
| Enrollments | Two students in `DBMS201` for `2026-Fall` |
| Class sessions | One conducted session and four scheduled future sessions |
| Attendance | One present mark and one absent mark for the conducted session |

All four demo accounts use `DemoPassword123!`. These are public demonstration credentials, not secrets; replace them before entering real data. Sample inserts use fixed keys and dates, are not idempotent, and should only be loaded into a clean project database.
