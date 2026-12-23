from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag(takes_context=True)
def sort_header(context, field, label):
    """A clickable column-header link that toggles sorting by `field` via ?sort=&dir=."""
    request = context["request"]
    current_sort = request.GET.get("sort", "")
    current_dir = request.GET.get("dir", "asc")
    is_active = current_sort == field
    next_dir = "desc" if is_active and current_dir == "asc" else "asc"
    arrow = ""
    if is_active:
        arrow = " ▲" if current_dir == "asc" else " ▼"

    params = request.GET.copy()
    params["sort"] = field
    params["dir"] = next_dir
    params.pop("page", None)

    return mark_safe(
        f'<a class="text-decoration-none text-reset" href="?{params.urlencode()}">'
        f"{escape(label)}{arrow}</a>"
    )
