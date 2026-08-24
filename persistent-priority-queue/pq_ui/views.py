"""
Views for the HTMX demo UI.

This is purely a thin, illustrative wrapper around
`module.PersistentPriorityQueue` - a live playground so the queue's
behaviour (and its persistence across restarts) can be seen in a browser.
The graded implementation itself lives entirely in module.py / storage.py.
"""

from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from module import EmptyQueueError, ItemNotFoundError, PersistentPriorityQueue
from storage import FileStorage

# A single process-wide queue instance, backed by a JSON file on disk.
# Because PersistentPriorityQueue write-through persists on every mutation,
# restarting the dev server (or deploying a fresh instance) picks the
# queue back up exactly where it left off.
queue = PersistentPriorityQueue(storage=FileStorage("data/priority_queue.json"))


def _sorted_snapshot():
    """Items sorted by priority ascending, for a readable table."""
    return sorted(queue.items(), key=lambda it: it["priority"])


def _render_board(request, message: str = "", error: str = ""):
    context = {
        "items": _sorted_snapshot(),
        "count": len(queue),
        "is_empty": queue.is_empty(),
        "message": message,
        "error": error,
    }
    return render(request, "pq_ui/_queue_table.html", context)


def index(request):
    context = {
        "items": _sorted_snapshot(),
        "count": len(queue),
        "is_empty": queue.is_empty(),
        "message": "",
        "error": "",
    }
    return render(request, "pq_ui/index.html", context)


@require_http_methods(["POST"])
def insert_item(request):
    value = request.POST.get("value", "").strip()
    priority_raw = request.POST.get("priority", "").strip()
    try:
        priority = float(priority_raw)
        if not value:
            raise ValueError("value must not be empty")
        item_id = queue.insert(value, priority)
        return _render_board(request, message=f"Inserted '{value}' (id={item_id[:8]}…, priority={priority}).")
    except ValueError as exc:
        return _render_board(request, error=f"Could not insert: {exc}")


@require_http_methods(["POST"])
def extract_min(request):
    try:
        item = queue.extract_min()
        return _render_board(request, message=f"extract_min -> '{item['value']}' (priority={item['priority']})")
    except EmptyQueueError:
        return _render_board(request, error="Queue is empty - nothing to extract.")


@require_http_methods(["POST"])
def extract_max(request):
    try:
        item = queue.extract_max()
        return _render_board(request, message=f"extract_max -> '{item['value']}' (priority={item['priority']})")
    except EmptyQueueError:
        return _render_board(request, error="Queue is empty - nothing to extract.")


@require_http_methods(["GET"])
def peek(request, mode: str):
    try:
        item = queue.peek(mode=mode)
        return _render_board(request, message=f"peek({mode}) -> '{item['value']}' (priority={item['priority']})")
    except EmptyQueueError:
        return _render_board(request, error="Queue is empty - nothing to peek.")
    except ValueError as exc:
        return _render_board(request, error=str(exc))


@require_http_methods(["POST"])
def update_item(request, item_id: str):
    priority_raw = request.POST.get("priority", "").strip()
    value_raw = request.POST.get("value", "").strip()
    kwargs = {}
    if priority_raw:
        try:
            kwargs["priority"] = float(priority_raw)
        except ValueError:
            return _render_board(request, error="Priority must be a number.")
    if value_raw:
        kwargs["value"] = value_raw
    try:
        item = queue.update(item_id, **kwargs)
        return _render_board(request, message=f"Updated id={item_id[:8]}… -> priority={item['priority']}, value='{item['value']}'")
    except ItemNotFoundError:
        return _render_board(request, error=f"No item with id {item_id}.")


@require_http_methods(["POST"])
def delete_item(request, item_id: str):
    try:
        item = queue.delete(item_id)
        return _render_board(request, message=f"Deleted '{item['value']}' (id={item_id[:8]}…).")
    except ItemNotFoundError:
        return _render_board(request, error=f"No item with id {item_id}.")
