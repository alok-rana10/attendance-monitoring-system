# Table relationships

| Parent | Child | Cardinality | Foreign key / rule |
|---|---|---|---|
| `users` | `students` | one user to zero or one student profile | `students.user_id` unique; role trigger requires `student` |
| `users` | `faculty` | one user to zero or one faculty profile | `faculty.user_id` unique; role trigger requires `faculty` |
| `faculty` | `subjects` | one faculty member to many subjects | `subjects.faculty_id`; delete restricted while referenced |
| `students` | `enrollments` | one student to many enrollment records | `enrollments.student_id`; delete restricted |
| `subjects` | `enrollments` | one subject to many enrollment records | `enrollments.subject_id`; delete restricted |
| `subjects` | `class_sessions` | one subject to many sessions | `class_sessions.subject_id`; delete restricted |
| `enrollments` | `attendance` | one enrollment to many attendance marks | `attendance.enrollment_id`; delete restricted |
| `class_sessions` | `attendance` | one session to many attendance marks | `attendance.session_id`; deleting session cascades its marks |

`enrollments` resolves the student-subject many-to-many relationship. The unique student/subject/term constraint permits re-enrollment in a later term but prevents duplicates in the same term. `attendance` is the associative fact between an enrollment and a class session, with one mark per pair.

The database cannot express the rule “the enrollment subject equals the session subject” using these independent foreign keys alone. Four triggers enforce it for insert/update operations. The analytics view joins the same relations and does not store a duplicate attendance percentage.
