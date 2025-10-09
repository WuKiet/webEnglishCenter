from pathlib import Path
from textwrap import dedent

path = Path('webEnglishCenter/main/views.py')
text = path.read_text(encoding='utf-8')
old = dedent("""
        upcoming_schedule_qs = Schedule.objects.select_related("class_group", "class_group__teacher").filter(
            date__gte=today
        ).order_by("date", "start_time")
        upcoming_schedule = [
            {
                "date": schedule.date,
                "class_name": schedule.class_group.name,
                "start_time": schedule.start_time.strftime("%H:%M"),
                "end_time": schedule.end_time.strftime("%H:%M"),
                "room": schedule.room or "Ðang c?p nh?t",
                "teacher": schedule.class_group.teacher.full_name if schedule.class_group.teacher else None,
                "status": schedule.status,
                "status_label": schedule.get_status_display(),
            }
            for schedule in upcoming_schedule_qs[:6]
        ]
""")
new = dedent("""
        upcoming_schedule_qs = Schedule.objects.select_related("class_group", "class_group__teacher").filter(
            date__gte=today
        ).order_by("date", "start_time")
        upcoming_schedule: list[dict[str, Any]] = []
        schedule_events: list[dict[str, Any]] = []
        for index, schedule in enumerate(upcoming_schedule_qs):
            room_text = schedule.room or "Updating"
            teacher_name = schedule.class_group.teacher.full_name if schedule.class_group.teacher else "Updating"
            start_dt = datetime.combine(schedule.date, schedule.start_time)
            end_dt = datetime.combine(schedule.date, schedule.end_time)
            if timezone.is_naive(start_dt):
                start_dt = timezone.make_aware(start_dt)
            if timezone.is_naive(end_dt):
                end_dt = timezone.make_aware(end_dt)
            schedule_events.append(
                {
                    "title": schedule.class_group.name,
                    "start": start_dt.isoformat(),
                    "end": end_dt.isoformat(),
                    "extendedProps": {"room": room_text, "teacher": teacher_name},
                }
            )
            if index < 6:
                upcoming_schedule.append(
                    {
                        "date": schedule.date,
                        "class_name": schedule.class_group.name,
                        "start_time": schedule.start_time.strftime("%H:%M"),
                        "end_time": schedule.end_time.strftime("%H:%M"),
                        "room": room_text,
                        "teacher": teacher_name,
                        "status": schedule.status,
                        "status_label": schedule.get_status_display(),
                    }
                )
""")
if old not in text:
    raise SystemExit('old schedule block not found')
text = text.replace(old, new)
path.write_text(text, encoding='utf-8')
