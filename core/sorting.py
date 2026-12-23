def sort_queryset(request, qs, fields, default=None):
    """Order `qs` by ?sort=<key>&dir=asc|desc, where `fields` maps query keys to ORM lookups.

    Falls back to `default` (an order_by() argument, or None to keep the model's Meta.ordering)
    when `sort` is missing or not one of the allowed keys.
    """
    lookup = fields.get(request.GET.get("sort"))
    if not lookup:
        return qs.order_by(default) if default else qs
    if request.GET.get("dir") == "desc":
        lookup = f"-{lookup}"
    return qs.order_by(lookup)
