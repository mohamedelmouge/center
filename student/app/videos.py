from django.views.decorators.http import require_safe

from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from student.app.auth import api_student
from video import grants as video_grants
from video import services as video_services

@require_safe
@api_student
def videos(request):
    """Only the videos for the subjects this student is enrolled in."""
    student = request.api_student
    rows = []
    for video, archived in video_services.library_for(student):
        row = video_services.video_row(video)
        row["archived"] = archived
        rows.append(row)
    return _json(
        {
            "center": _center_payload(),
            "count": len(rows),
            "videos": [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "note": row["note"],
                    "group": row["group"],
                    "archived": row["archived"],
                    "thumb": (
                        request.build_absolute_uri(
                            f"/thumb/{row['id']}/{video_grants.make_grant(row['id'], student.user_id)}/"
                        )
                        if row["youtube_id"]
                        else ""
                    ),
                    "play": request.build_absolute_uri(
                        f"/play/{row['id']}/{video_grants.make_grant(row['id'], student.user_id)}/"
                    ),
                    "date": row["date"].isoformat() if hasattr(row["date"], "isoformat") else str(row["date"]),
                }
                for row in rows
            ],
        }
    )
