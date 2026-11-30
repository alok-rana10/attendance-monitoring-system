-- Parameterized MySQL report queries. Date filters apply to conducted class sessions.
-- Student and faculty scope is always supplied by the authenticated Flask route.

-- query: report_student_summary
SELECT
    st.student_id,
    st.student_number,
    su.full_name AS student_name,
    sub.subject_id,
    sub.subject_code,
    sub.name AS subject_name,
    sub.semester,
    fu.full_name AS faculty_name,
    e.term,
    e.status AS enrollment_status,
    COUNT(cs.session_id) AS total_classes,
    COALESCE(SUM(CASE
        WHEN a.status IN ('present', 'late') THEN 1 ELSE 0
    END), 0) AS attended_classes,
    COALESCE(SUM(CASE
        WHEN cs.session_id IS NOT NULL
         AND (a.status = 'absent' OR a.attendance_id IS NULL)
        THEN 1 ELSE 0
    END), 0) AS missed_classes,
    COALESCE(SUM(CASE
        WHEN a.status = 'excused' THEN 1 ELSE 0
    END), 0) AS excused_classes,
    ROUND(
        100.0 * SUM(CASE WHEN a.status IN ('present', 'late') THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE
            WHEN cs.session_id IS NOT NULL AND (a.status IS NULL OR a.status <> 'excused')
            THEN 1 ELSE 0
        END), 0),
        2
    ) AS attendance_percentage,
    CASE
        WHEN v.effective_classes > 0
         AND 100.0 * v.attended_classes / v.effective_classes < :threshold
        THEN TRUE ELSE FALSE
    END AS is_shortage
FROM enrollments AS e
INNER JOIN students AS st ON st.student_id = e.student_id
INNER JOIN users AS su ON su.user_id = st.user_id
INNER JOIN subjects AS sub ON sub.subject_id = e.subject_id
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
INNER JOIN users AS fu ON fu.user_id = f.user_id
LEFT JOIN v_student_subject_attendance AS v ON v.enrollment_id = e.enrollment_id
LEFT JOIN class_sessions AS cs
    ON cs.subject_id = e.subject_id
   AND cs.session_date >= e.enrollment_date
   AND (
       cs.session_date < CURRENT_DATE
       OR (cs.session_date = CURRENT_DATE AND cs.start_time <= CURRENT_TIME)
   )
   AND (:start_date IS NULL OR cs.session_date >= :start_date)
   AND (:end_date IS NULL OR cs.session_date <= :end_date)
LEFT JOIN attendance AS a
    ON a.enrollment_id = e.enrollment_id
   AND a.session_id = cs.session_id
WHERE (:student_id IS NULL OR st.student_id = :student_id)
  AND (:subject_id IS NULL OR sub.subject_id = :subject_id)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
  AND (
      :search = ''
      OR su.full_name LIKE CONCAT('%', :search, '%')
      OR st.student_number LIKE CONCAT('%', :search, '%')
      OR sub.subject_code LIKE CONCAT('%', :search, '%')
      OR sub.name LIKE CONCAT('%', :search, '%')
  )
GROUP BY
    st.student_id, st.student_number, su.full_name,
    sub.subject_id, sub.subject_code, sub.name, sub.semester, fu.full_name,
    e.enrollment_id, e.term, e.status,
    v.effective_classes, v.attended_classes
ORDER BY su.full_name, sub.subject_code, e.term

-- query: report_subject_summary
SELECT
    sub.subject_id,
    sub.subject_code,
    sub.name AS subject_name,
    sub.semester,
    fu.full_name AS faculty_name,
    COUNT(DISTINCT e.enrollment_id) AS enrollment_count,
    COUNT(cs.session_id) AS total_classes,
    COALESCE(SUM(CASE
        WHEN a.status IN ('present', 'late') THEN 1 ELSE 0
    END), 0) AS attended_classes,
    COALESCE(SUM(CASE
        WHEN cs.session_id IS NOT NULL
         AND (a.status = 'absent' OR a.attendance_id IS NULL)
        THEN 1 ELSE 0
    END), 0) AS missed_classes,
    COALESCE(SUM(CASE
        WHEN a.status = 'excused' THEN 1 ELSE 0
    END), 0) AS excused_classes,
    ROUND(
        100.0 * SUM(CASE WHEN a.status IN ('present', 'late') THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE
            WHEN cs.session_id IS NOT NULL AND (a.status IS NULL OR a.status <> 'excused')
            THEN 1 ELSE 0
        END), 0),
        2
    ) AS attendance_percentage,
    COUNT(DISTINCT CASE
        WHEN v.effective_classes > 0
         AND 100.0 * v.attended_classes / v.effective_classes < :threshold
        THEN e.enrollment_id
    END) AS shortage_students
FROM subjects AS sub
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
INNER JOIN users AS fu ON fu.user_id = f.user_id
LEFT JOIN enrollments AS e
    ON e.subject_id = sub.subject_id
   AND (:student_id IS NULL OR e.student_id = :student_id)
LEFT JOIN v_student_subject_attendance AS v
    ON v.enrollment_id = e.enrollment_id
LEFT JOIN class_sessions AS cs
    ON cs.subject_id = sub.subject_id
   AND e.enrollment_id IS NOT NULL
   AND cs.session_date >= e.enrollment_date
   AND (
       cs.session_date < CURRENT_DATE
       OR (cs.session_date = CURRENT_DATE AND cs.start_time <= CURRENT_TIME)
   )
   AND (:start_date IS NULL OR cs.session_date >= :start_date)
   AND (:end_date IS NULL OR cs.session_date <= :end_date)
LEFT JOIN attendance AS a
    ON a.enrollment_id = e.enrollment_id
   AND a.session_id = cs.session_id
WHERE (:subject_id IS NULL OR sub.subject_id = :subject_id)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
  AND (
      :search = ''
      OR sub.subject_code LIKE CONCAT('%', :search, '%')
      OR sub.name LIKE CONCAT('%', :search, '%')
      OR fu.full_name LIKE CONCAT('%', :search, '%')
  )
GROUP BY sub.subject_id, sub.subject_code, sub.name, sub.semester, fu.full_name
ORDER BY sub.semester, sub.subject_code

-- query: report_shortages
SELECT
    v.enrollment_id,
    st.student_id,
    st.student_number,
    su.full_name AS student_name,
    sub.subject_id,
    sub.subject_code,
    sub.name AS subject_name,
    fu.full_name AS faculty_name,
    v.term,
    v.total_classes,
    v.attended_classes,
    v.missed_classes,
    v.excused_classes,
    v.effective_classes,
    ROUND(100.0 * v.attended_classes / NULLIF(v.effective_classes, 0), 2)
        AS attendance_percentage,
    (
        SELECT COUNT(*)
        FROM class_sessions AS future_cs
        WHERE future_cs.subject_id = v.subject_id
          AND future_cs.session_date >= v.enrollment_date
          AND (
              future_cs.session_date > CURRENT_DATE
              OR (
                  future_cs.session_date = CURRENT_DATE
                  AND future_cs.start_time > CURRENT_TIME
              )
          )
    ) AS remaining_classes
FROM v_student_subject_attendance AS v
INNER JOIN students AS st ON st.student_id = v.student_id
INNER JOIN users AS su ON su.user_id = st.user_id
INNER JOIN subjects AS sub ON sub.subject_id = v.subject_id
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
INNER JOIN users AS fu ON fu.user_id = f.user_id
WHERE v.enrollment_status = 'active'
  AND v.effective_classes > 0
  AND 100.0 * v.attended_classes / v.effective_classes < :threshold
  AND (:student_id IS NULL OR st.student_id = :student_id)
  AND (:subject_id IS NULL OR sub.subject_id = :subject_id)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
  AND (
      :search = ''
      OR su.full_name LIKE CONCAT('%', :search, '%')
      OR st.student_number LIKE CONCAT('%', :search, '%')
      OR sub.subject_code LIKE CONCAT('%', :search, '%')
      OR sub.name LIKE CONCAT('%', :search, '%')
  )
  AND (
      (:start_date IS NULL AND :end_date IS NULL)
      OR EXISTS (
          SELECT 1
          FROM class_sessions AS filtered_cs
          WHERE filtered_cs.subject_id = v.subject_id
            AND filtered_cs.session_date >= v.enrollment_date
            AND (
                filtered_cs.session_date < CURRENT_DATE
                OR (
                    filtered_cs.session_date = CURRENT_DATE
                    AND filtered_cs.start_time <= CURRENT_TIME
                )
            )
            AND (:start_date IS NULL OR filtered_cs.session_date >= :start_date)
            AND (:end_date IS NULL OR filtered_cs.session_date <= :end_date)
      )
  )
ORDER BY attendance_percentage, su.full_name, sub.subject_code

-- query: report_date_summary
SELECT
    cs.session_date,
    sub.subject_code,
    sub.name AS subject_name,
    fu.full_name AS faculty_name,
    COUNT(DISTINCT cs.session_id) AS sessions_conducted,
    COUNT(DISTINCT e.enrollment_id) AS enrolled_students,
    COALESCE(SUM(CASE
        WHEN a.status IN ('present', 'late') THEN 1 ELSE 0
    END), 0) AS attended_classes,
    COALESCE(SUM(CASE
        WHEN a.status = 'absent' OR a.attendance_id IS NULL THEN 1 ELSE 0
    END), 0) AS missed_classes,
    COALESCE(SUM(CASE
        WHEN a.status = 'excused' THEN 1 ELSE 0
    END), 0) AS excused_classes,
    ROUND(
        100.0 * SUM(CASE WHEN a.status IN ('present', 'late') THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN a.status = 'excused' THEN 0 ELSE 1 END), 0),
        2
    ) AS attendance_percentage
FROM class_sessions AS cs
INNER JOIN subjects AS sub ON sub.subject_id = cs.subject_id
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
INNER JOIN users AS fu ON fu.user_id = f.user_id
INNER JOIN enrollments AS e
    ON e.subject_id = sub.subject_id
   AND e.status = 'active'
   AND e.enrollment_date <= cs.session_date
LEFT JOIN attendance AS a
    ON a.enrollment_id = e.enrollment_id
   AND a.session_id = cs.session_id
INNER JOIN students AS st ON st.student_id = e.student_id
INNER JOIN users AS su ON su.user_id = st.user_id
WHERE (
        cs.session_date < CURRENT_DATE
        OR (cs.session_date = CURRENT_DATE AND cs.start_time <= CURRENT_TIME)
    )
  AND (:start_date IS NULL OR cs.session_date >= :start_date)
  AND (:end_date IS NULL OR cs.session_date <= :end_date)
  AND (:student_id IS NULL OR st.student_id = :student_id)
  AND (:subject_id IS NULL OR sub.subject_id = :subject_id)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
  AND (
      :search = ''
      OR su.full_name LIKE CONCAT('%', :search, '%')
      OR st.student_number LIKE CONCAT('%', :search, '%')
      OR sub.subject_code LIKE CONCAT('%', :search, '%')
      OR sub.name LIKE CONCAT('%', :search, '%')
  )
GROUP BY cs.session_date, sub.subject_code, sub.name, fu.full_name
ORDER BY cs.session_date DESC, sub.subject_code

-- query: report_student_choices
SELECT DISTINCT st.student_id, st.student_number, u.full_name
FROM students AS st
INNER JOIN users AS u ON u.user_id = st.user_id
LEFT JOIN enrollments AS e ON e.student_id = st.student_id
LEFT JOIN subjects AS sub ON sub.subject_id = e.subject_id
LEFT JOIN faculty AS f ON f.faculty_id = sub.faculty_id
WHERE (:student_id IS NULL OR st.student_id = :student_id)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
ORDER BY u.full_name, st.student_number

-- query: report_subject_choices
SELECT DISTINCT sub.subject_id, sub.subject_code, sub.name
FROM subjects AS sub
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
LEFT JOIN enrollments AS e ON e.subject_id = sub.subject_id
WHERE (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
  AND (:student_id IS NULL OR e.student_id = :student_id)
ORDER BY sub.subject_code
