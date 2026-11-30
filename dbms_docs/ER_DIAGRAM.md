# Entity-relationship diagram

```mermaid
erDiagram
    USERS ||--o| STUDENTS : "has profile"
    USERS ||--o| FACULTY : "has profile"
    FACULTY ||--o{ SUBJECTS : teaches
    STUDENTS ||--o{ ENROLLMENTS : registers
    SUBJECTS ||--o{ ENROLLMENTS : includes
    SUBJECTS ||--o{ CLASS_SESSIONS : schedules
    ENROLLMENTS ||--o{ ATTENDANCE : records
    CLASS_SESSIONS ||--o{ ATTENDANCE : has

    USERS {
        bigint user_id PK
        varchar full_name
        varchar email UK
        varchar password_hash
        enum role
        boolean is_active
        timestamp created_at
    }
    STUDENTS {
        bigint student_id PK
        bigint user_id FK,UK
        varchar student_number UK
        varchar program
        tinyint academic_year
    }
    FACULTY {
        bigint faculty_id PK
        bigint user_id FK,UK
        varchar employee_number UK
        varchar department
    }
    SUBJECTS {
        bigint subject_id PK
        varchar subject_code UK
        varchar name
        decimal credits
        tinyint semester
        bigint faculty_id FK
    }
    ENROLLMENTS {
        bigint enrollment_id PK
        bigint student_id FK
        bigint subject_id FK
        varchar term
        date enrollment_date
        enum status
    }
    CLASS_SESSIONS {
        bigint session_id PK
        bigint subject_id FK
        date session_date
        time start_time
        smallint duration_minutes
        varchar topic
    }
    ATTENDANCE {
        bigint attendance_id PK
        bigint enrollment_id FK
        bigint session_id FK
        enum status
        timestamp marked_at
        varchar notes
    }
```

`schema.sql` is the authoritative DDL. Entity attributes, indexes, foreign-key actions, and checks are listed in [SCHEMA.md](SCHEMA.md).
