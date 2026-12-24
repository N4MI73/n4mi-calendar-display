-- 0009_after_done.sql — v1.5: a household reminder counted from when it was done (CAL-013).
--
-- household_reminders.after_done_days: NULL for every existing reminder, which
--   keeps its calendar pattern. A number N means: shows from start_date until
--   someone taps "I did it", then again N days after the day it was ticked.
--   Such a reminder always carries over (carry_over = 1): without a tick there
--   is no day to count from. Its rrule column holds a plain daily rule only
--   because the column can't be empty; the dates come from after_done_days.
-- The server backs up the database before applying this migration.

ALTER TABLE household_reminders ADD COLUMN after_done_days INTEGER
    CHECK (after_done_days IS NULL OR after_done_days >= 1);
