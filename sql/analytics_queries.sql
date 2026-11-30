-- Attendance analytics view and parameterized MySQL queries.
-- Unmarked sessions are classified as missed. Excused sessions remain in the
-- conducted-session total but are excluded from the effective percentage base.
-- Today's classes count as conducted only after their scheduled start time.
-- view: v_student_subject_attendance
CREATE OR REPLACE VIEW v_student_subject_attendance AS
SELECT
    e.enrollment_id,
    e.student_id,
    e.subject_id,
    e.term,
    e.status AS enrollment_status,
    e.enrollment_date,
    COUNT(cs.session_id) AS total_classes,
    COALESCE(SUM(CASE
        WHEN a.status IN ('present', 'late') THEN 1 ELSE 0
    END), 0) AS attended_classes,
    COALESCE(SUM(CASE
        WHEN a.status = 'absent'
          OR (cs.session_id IS NOT NULL AND a.attendance_id IS NULL)
        THEN 1 ELSE 0
    END), 0) AS missed_classes,
    COALESCE(SUM(CASE
        WHEN a.status = 'excused' THEN 1 ELSE 0
    END), 0) AS excused_classes,
    COALESCE(SUM(CASE
        WHEN cs.session_id IS NOT NULL AND a.attendance_id IS NULL
        THEN 1 ELSE 0
    END), 0) AS unmarked_classes,
    COALESCE(SUM(CASE
        WHEN cs.session_id IS NOT NULL AND (a.status IS NULL OR a.status <> 'excused')
        THEN 1 ELSE 0
    END), 0) AS effective_classes
FROM enrollments AS e
LEFT JOIN class_sessions AS cs
    ON cs.subject_id = e.subject_id
   AND cs.session_date >= e.enrollment_date
   AND (
       cs.session_date < CURRENT_DATE
       OR (cs.session_date = CURRENT_DATE AND cs.start_time <= CURRENT_TIME)
   )
LEFT JOIN attendance AS a
    ON a.enrollment_id = e.enrollment_id
   AND a.session_id = cs.session_id
GROUP BY
    e.enrollment_id,
    e.student_id,
    e.subject_id,
    e.term,
    e.status,
    e.enrollment_date;

-- query: analytics_enrollment_rows
SELECT
    v.enrollment_id,
    v.student_id,
    v.subject_id,
    v.term,
    v.enrollment_status,
    v.enrollment_date,
    st.student_number,
    su.full_name AS student_name,
    sub.subject_code,
    sub.name AS subject_name,
    sub.semester,
    fu.full_name AS faculty_name,
    v.total_classes,
    v.attended_classes,
    v.missed_classes,
    v.excused_classes,
    v.unmarked_classes,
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
  AND (:student_id IS NULL OR v.student_id = :student_id)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
ORDER BY su.full_name, sub.subject_code, v.term

-- query: analytics_shortage_summary
SELECT
    COUNT(*) AS active_enrollments,
    COALESCE(SUM(CASE WHEN v.effective_classes > 0 THEN 1 ELSE 0 END), 0)
        AS enrollments_with_data,
    COALESCE(SUM(CASE WHEN v.effective_classes = 0 THEN 1 ELSE 0 END), 0)
        AS enrollments_without_data,
    COALESCE(SUM(CASE
        WHEN v.effective_classes > 0
         AND 100.0 * v.attended_classes / v.effective_classes < :threshold
        THEN 1 ELSE 0
    END), 0) AS shortage_count,
    COALESCE(SUM(v.attended_classes), 0) AS total_attended,
    COALESCE(SUM(v.missed_classes), 0) AS total_missed,
    COALESCE(ROUND(
        100.0 * SUM(v.attended_classes) / NULLIF(SUM(v.effective_classes), 0),
        2
    ), 0) AS average_attendance
FROM v_student_subject_attendance AS v
INNER JOIN subjects AS sub ON sub.subject_id = v.subject_id
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
WHERE v.enrollment_status = 'active'
  AND (:student_id IS NULL OR v.student_id = :student_id)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)

-- query: analytics_student_summary
SELECT
    st.student_id,
    st.student_number,
    u.full_name AS student_name,
    COUNT(DISTINCT v.enrollment_id) AS active_subjects,
    SUM(v.total_classes) AS total_classes,
    SUM(v.attended_classes) AS attended_classes,
    SUM(v.missed_classes) AS missed_classes,
    SUM(v.excused_classes) AS excused_classes,
    SUM(v.effective_classes) AS effective_classes,
    ROUND(100.0 * SUM(v.attended_classes) / NULLIF(SUM(v.effective_classes), 0), 2)
        AS attendance_percentage,
    SUM(CASE
        WHEN v.effective_classes > 0
         AND 100.0 * v.attended_classes / v.effective_classes < :threshold
        THEN 1 ELSE 0
    END) AS shortage_subjects
FROM v_student_subject_attendance AS v
INNER JOIN students AS st ON st.student_id = v.student_id
INNER JOIN users AS u ON u.user_id = st.user_id
WHERE v.enrollment_status = 'active'
GROUP BY st.student_id, st.student_number, u.full_name
HAVING SUM(v.effective_classes) > 0
ORDER BY attendance_percentage, u.full_name

-- query: analytics_subject_summary
SELECT
    sub.subject_id,
    sub.subject_code,
    sub.name AS subject_name,
    sub.semester,
    f.faculty_id,
    fu.full_name AS faculty_name,
    COUNT(DISTINCT v.enrollment_id) AS active_enrollments,
    COALESCE(SUM(v.total_classes), 0) AS total_classes,
    COALESCE(SUM(v.attended_classes), 0) AS attended_classes,
    COALESCE(SUM(v.missed_classes), 0) AS missed_classes,
    COALESCE(SUM(v.excused_classes), 0) AS excused_classes,
    COALESCE(SUM(v.effective_classes), 0) AS effective_classes,
    ROUND(100.0 * SUM(v.attended_classes) / NULLIF(SUM(v.effective_classes), 0), 2)
        AS attendance_percentage,
    COUNT(DISTINCT CASE
        WHEN v.effective_classes > 0
         AND 100.0 * v.attended_classes / v.effective_classes < :threshold
        THEN v.enrollment_id
    END) AS shortage_students
FROM subjects AS sub
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
INNER JOIN users AS fu ON fu.user_id = f.user_id
LEFT JOIN v_student_subject_attendance AS v
    ON v.subject_id = sub.subject_id
   AND v.enrollment_status = 'active'
   AND (:student_id IS NULL OR v.student_id = :student_id)
WHERE (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
  AND (
      :student_id IS NULL
      OR EXISTS (
          SELECT 1
          FROM v_student_subject_attendance AS student_v
          WHERE student_v.subject_id = sub.subject_id
            AND student_v.student_id = :student_id
            AND student_v.enrollment_status = 'active'
      )
  )
GROUP BY
    sub.subject_id, sub.subject_code, sub.name, sub.semester,
    f.faculty_id, fu.full_name
HAVING COUNT(DISTINCT v.enrollment_id) > 0
ORDER BY sub.semester, sub.subject_code

-- query: analytics_shortage_list
SELECT
    v.enrollment_id,
    st.student_id,
    st.student_number,
    su.full_name AS student_name,
    sub.subject_code,
    sub.name AS subject_name,
    fu.full_name AS faculty_name,
    v.term,
    v.total_classes,
    v.attended_classes,
    v.missed_classes,
    v.excused_classes,
    v.unmarked_classes,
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
  AND (:student_id IS NULL OR v.student_id = :student_id)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
ORDER BY attendance_percentage, su.full_name, sub.subject_code

-- query: analytics_faculty_statistics
SELECT
    f.faculty_id,
    f.employee_number,
    u.full_name AS faculty_name,
    COUNT(DISTINCT sub.subject_id) AS subject_count,
    COUNT(DISTINCT v.enrollment_id) AS active_enrollments,
    COUNT(DISTINCT CASE
        WHEN v.effective_classes > 0
         AND 100.0 * v.attended_classes / v.effective_classes < :threshold
        THEN v.enrollment_id
    END) AS shortage_students,
    COALESCE(SUM(v.attended_classes), 0) AS attended_classes,
    COALESCE(SUM(v.missed_classes), 0) AS missed_classes,
    ROUND(100.0 * SUM(v.attended_classes) / NULLIF(SUM(v.effective_classes), 0), 2)
        AS attendance_percentage
FROM faculty AS f
INNER JOIN users AS u ON u.user_id = f.user_id
LEFT JOIN subjects AS sub ON sub.faculty_id = f.faculty_id
LEFT JOIN v_student_subject_attendance AS v
    ON v.subject_id = sub.subject_id
   AND v.enrollment_status = 'active'
GROUP BY f.faculty_id, f.employee_number, u.full_name
ORDER BY subject_count DESC, u.full_name

-- query: analytics_attendance_distribution
SELECT
    CASE
        WHEN v.effective_classes = 0 THEN 'No records'
        WHEN 100.0 * v.attended_classes / v.effective_classes < :threshold
            THEN 'Below threshold'
        ELSE 'At or above threshold'
    END AS attendance_band,
    COUNT(*) AS enrollment_count
FROM v_student_subject_attendance AS v
INNER JOIN subjects AS sub ON sub.subject_id = v.subject_id
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
WHERE v.enrollment_status = 'active'
  AND (:student_id IS NULL OR v.student_id = :student_id)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
GROUP BY attendance_band
ORDER BY CASE attendance_band
    WHEN 'Below threshold' THEN 1
    WHEN 'At or above threshold' THEN 2
    ELSE 3
END

-- query: analytics_attendance_trend
SELECT
    cs.session_date,
    COUNT(DISTINCT cs.session_id) AS sessions_conducted,
    SUM(CASE
        WHEN a.status IN ('present', 'late') THEN 1 ELSE 0
    END) AS attended_classes,
    SUM(CASE
        WHEN a.status = 'absent' OR a.attendance_id IS NULL THEN 1 ELSE 0
    END) AS missed_classes,
    ROUND(
        100.0 * SUM(CASE WHEN a.status IN ('present', 'late') THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN a.status = 'excused' THEN 0 ELSE 1 END), 0),
        2
    ) AS attendance_percentage
FROM class_sessions AS cs
INNER JOIN subjects AS sub ON sub.subject_id = cs.subject_id
INNER JOIN faculty AS f ON f.faculty_id = sub.faculty_id
INNER JOIN enrollments AS e
    ON e.subject_id = sub.subject_id
   AND e.status = 'active'
   AND e.enrollment_date <= cs.session_date
LEFT JOIN attendance AS a
    ON a.enrollment_id = e.enrollment_id
   AND a.session_id = cs.session_id
WHERE (
        cs.session_date < CURRENT_DATE
        OR (cs.session_date = CURRENT_DATE AND cs.start_time <= CURRENT_TIME)
    )
  AND (:student_id IS NULL OR e.student_id = :student_id)
  AND (:faculty_user_id IS NULL OR f.user_id = :faculty_user_id)
GROUP BY cs.session_date
HAVING SUM(CASE WHEN a.status = 'excused' THEN 0 ELSE 1 END) > 0
ORDER BY cs.session_date DESC
LIMIT 20
